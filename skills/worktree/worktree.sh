#!/usr/bin/env bash

set -uo pipefail

# Files/folders not tracked by git that are linked (symlink) from the source
# worktree into the new worktree. Replaced by the [link] section of the repo's
# .worktree-config if it has one.
LINK_NAMES=("node_modules" ".env")

# Per-repo configuration file, at the root of the worktree.
CONFIG_NAME=".worktree-config"

# Commands to run in a new worktree (the [run] section of the config).
RUN_CMDS=()

usage() {
    cat <<'EOF'
USAGE:
    worktree.sh                          Lists the worktrees (branch and path)
    worktree.sh add <branch> [path]      Creates a worktree on <branch> in [path]
                                         (<branch> is created from master, or
                                         main, if it does not exist; default
                                         [path]: <repo>-<normalized branch>,
                                         next to the main repo)
    worktree.sh remove|rm <branch|path> [-k|-d|-D]
                                         Removes a worktree, then the branch:
                                         -k  keeps it
                                         -d  deletes it (refused if unmerged)
                                         -D  deletes it even if unmerged
                                         no option: asks (if on a terminal)

CONFIGURATION (.worktree-config at the repo root, optional):
    [link]          Untracked files/folders to link (symlink) into the new
    node_modules    worktree. Replaces the default list (node_modules, .env).
    .env            Without '/': this name, at any depth (<= 4).
    apps/*/.env     With '/': a path from the root (globs allowed).

    [run]           Commands run (bash) in the new worktree, in order, after
    pnpm install    the links; stops at the first one that fails.
                    Variables: $WORKTREE_SOURCE, $WORKTREE_BRANCH.

    Blank lines and lines starting with '#' are ignored. Read from the current
    worktree, else from the main worktree; linked itself if it is untracked.
EOF
}

die() {
    echo "worktree.sh: $*" >&2
    exit 1
}

# --- Helpers ----------------------------------------------------------------

# Prints one "path<TAB>branch" line per worktree.
wt_entries() {
    git worktree list --porcelain | awk '
        /^worktree / { if (path != "") print path "\t" branch; path = substr($0, 10); branch = "(detached)" }
        /^branch /   { branch = $2; sub("^refs/heads/", "", branch) }
        /^bare$/     { branch = "(bare)" }
        END          { if (path != "") print path "\t" branch }
    '
}

# Strips leading and trailing whitespace.
trim() {
    local s="$1"
    s="${s#"${s%%[![:space:]]*}"}"
    printf '%s' "${s%"${s##*[![:space:]]}"}"
}

# Loads the .worktree-config of the first given folder that has one:
# the [link] section replaces LINK_NAMES, the [run] section fills RUN_CMDS.
load_config() {
    local dir file="" line n=0 section="" has_link=0
    local -a links=()

    for dir in "$@"; do
        [ -n "$dir" ] && [ -f "$dir/$CONFIG_NAME" ] && { file="$dir/$CONFIG_NAME"; break; }
    done
    [ -n "$file" ] || return 0

    while IFS= read -r line || [ -n "$line" ]; do
        n=$((n + 1))
        line=$(trim "${line%$'\r'}")
        case "$line" in
            ""|"#"*) continue ;;
            "[link]") section=link; has_link=1; continue ;;
            "[run]")  section=run; continue ;;
            "["*"]")  die "$file:$n: unknown section '$line'" ;;
        esac
        case "$section" in
            link)
                case "/$line/" in
                    */../*) die "$file:$n: '..' not allowed in '$line'" ;;
                esac
                links+=("$line")
                ;;
            run) RUN_CMDS+=("$line") ;;
            *)   die "$file:$n: line outside a [link] or [run] section" ;;
        esac
    done < "$file"

    [ "$has_link" -eq 1 ] && LINK_NAMES=("${links[@]}")
    return 0
}

# Lists (as absolute paths) the files/folders named by LINK_NAMES, plus the
# .worktree-config at the root. A name without '/' is searched at any depth
# (never descending into .git nor into a match already found); a name with '/'
# is a path (glob) from the root.
find_candidates() {
    local root="$1" entry match
    local -a expr=() paths=()

    for entry in "${LINK_NAMES[@]}" "/$CONFIG_NAME"; do
        entry="${entry%/}"
        case "$entry" in
            "") ;;
            */*) paths+=("${entry#/}") ;;
            *)
                [ "${#expr[@]}" -gt 0 ] && expr+=(-o)
                expr+=(-name "$entry")
                ;;
        esac
    done

    if [ "${#expr[@]}" -gt 0 ]; then
        find "$root" -mindepth 1 -maxdepth 4 \
            -name .git -prune -o \
            \( "${expr[@]}" \) -print -prune 2>/dev/null
    fi

    for entry in "${paths[@]}"; do
        while IFS= read -r match; do
            [ -n "$match" ] && printf '%s/%s\n' "$root" "$match"
        done < <(cd "$root" && compgen -G "$entry")
    done
}

# True if the path (relative to $root) is not tracked by git (not in the index).
is_untracked() {
    local root="$1" rel="$2"
    [ -z "$(git -C "$root" ls-files -- "$rel")" ]
}

# --- Commands ---------------------------------------------------------------

cmd_list() {
    local path branch width=0
    local -a paths=() branches=()

    while IFS=$'\t' read -r path branch; do
        paths+=("$path")
        branches+=("$branch")
        [ "${#branch}" -gt "$width" ] && width="${#branch}"
    done < <(wt_entries)

    local i
    for i in "${!paths[@]}"; do
        printf '%-*s  %s\n' "$width" "${branches[$i]}" "${paths[$i]}"
    done
}

# Creates the symlinks from the source worktree into the new worktree.
link_extras() {
    local src="$1" dest="$2"
    local found rel target

    while IFS= read -r found; do
        rel="${found#"$src"/}"
        is_untracked "$src" "$rel" || continue

        # If the source is itself a link, point to the real target.
        target=$(readlink -f "$found") || continue
        [ -n "$target" ] || continue

        if [ -e "$dest/$rel" ] || [ -L "$dest/$rel" ]; then
            continue
        fi

        mkdir -p "$(dirname "$dest/$rel")"
        ln -s "$target" "$dest/$rel" && echo "linked $rel -> $target"
    done < <(find_candidates "$src")
}

# Runs the RUN_CMDS commands in the new worktree.
run_setup() {
    local src="$1" dest="$2" branch="$3" cmd

    for cmd in "${RUN_CMDS[@]}"; do
        echo "running: $cmd"
        if ! (cd "$dest" && WORKTREE_SOURCE="$src" WORKTREE_BRANCH="$branch" bash -c "$cmd"); then
            die "command failed: $cmd (worktree kept at $dest)"
        fi
    done
}

# Branch name usable in a folder name: every character outside [A-Za-z0-9._-]
# becomes '-', consecutive dashes merged, leading/trailing dashes removed.
normalize_branch() {
    printf '%s' "$1" | sed -E 's/[^A-Za-z0-9._-]+/-/g; s/-+/-/g; s/^-//; s/-$//'
}

# Path of the main worktree (the base repo).
main_worktree() {
    wt_entries | head -n1 | cut -f1
}

cmd_add() {
    [ $# -eq 1 ] || [ $# -eq 2 ] || { usage; exit 1; }
    local branch="$1" path="${2:-}" src dest base_repo start=""

    git check-ref-format --branch "$branch" >/dev/null 2>&1 \
        || die "invalid branch name '$branch'"

    if ! git show-ref --verify --quiet "refs/heads/$branch"; then
        if git show-ref --verify --quiet refs/heads/master; then
            start=master
        elif git show-ref --verify --quiet refs/heads/main; then
            start=main
        else
            die "branch '$branch' does not exist and neither master nor main does"
        fi
    fi

    if [ -z "$path" ]; then
        base_repo=$(main_worktree)
        [ -n "$base_repo" ] || die "cannot find the main worktree"
        path="$(dirname "$base_repo")/$(basename "$base_repo")-$(normalize_branch "$branch")"
    fi

    if [ -e "$path" ] || [ -L "$path" ]; then
        die "path '$path' already exists"
    fi

    src=$(git rev-parse --show-toplevel) || exit 1
    load_config "$src" "$(main_worktree)"

    mkdir -p "$(dirname "$path")" || exit 1
    if [ -n "$start" ]; then
        echo "creating branch '$branch' from '$start'"
        git worktree add -b "$branch" "$path" "$start" || exit 1
    else
        git worktree add "$path" "$branch" || exit 1
    fi

    dest=$(cd "$path" && pwd) || exit 1
    link_extras "$src" "$dest"
    run_setup "$src" "$dest" "$branch"
}

# True if the path is a symlink, or a folder holding only symlinks (so
# entirely created by 'add').
only_links() {
    local path="$1"

    [ -L "$path" ] && return 0
    [ -d "$path" ] || return 1

    # find does not follow links, so it never descends into node_modules & co.
    [ -z "$(find "$path" -mindepth 1 ! -type l ! -type d -print -quit)" ]
}

# Fails if the worktree has uncommitted changes.
# The symlinks created by 'add' do not count as changes.
check_clean() {
    local path="$1" line file dirty=""

    while IFS= read -r -d '' line; do
        file="${line:3}"
        if [ "${line:0:2}" = "??" ] && only_links "$path/${file%/}"; then
            continue
        fi
        dirty+="$line"$'\n'
    done < <(git -C "$path" status --porcelain -z)

    if [ -n "$dirty" ]; then
        echo "worktree.sh: '$path' has uncommitted changes:" >&2
        printf '%s' "$dirty" >&2
        exit 1
    fi
}

# Removes the symlinks created by 'add' (without touching their targets).
remove_links() {
    local path="$1" found

    while IFS= read -r found; do
        [ -L "$found" ] && rm -f "$found"
    done < <(find_candidates "$path")
}

cmd_remove() {
    # mode: ask (asks if on a terminal), keep, delete (-d), force (-D).
    local target="" mode=ask abs path branch found="" arg
    for arg in "$@"; do
        case "$arg" in
            -k|--keep-branch)   mode=keep ;;
            -d|--delete-branch) mode=delete ;;
            -D|--force-delete-branch) mode=force ;;
            -*)                 usage; exit 1 ;;
            *)  [ -z "$target" ] || { usage; exit 1; }; target="$arg" ;;
        esac
    done
    [ -n "$target" ] || { usage; exit 1; }

    abs=$(readlink -f "$target" 2>/dev/null)

    while IFS=$'\t' read -r path branch; do
        if [ "$branch" = "$target" ] || [ "$path" = "$target" ] || { [ -n "$abs" ] && [ "$path" = "$abs" ]; }; then
            found="$path"
            break
        fi
    done < <(wt_entries)

    [ -n "$found" ] || die "no worktree matching '$target'"
    [ "$found" = "$(git rev-parse --show-toplevel)" ] \
        && die "refusing to remove the current worktree"

    load_config "$found" "$(main_worktree)"
    check_clean "$found"
    remove_links "$found"

    git worktree remove "$found" || exit 1
    echo "removed $found"

    case "$branch" in
        "(detached)"|"(bare)") return 0 ;;
    esac

    case "$mode" in
        keep)   return 0 ;;
        delete) git branch -d "$branch" || exit 1; return 0 ;;
        force)  git branch -D "$branch" || exit 1; return 0 ;;
    esac

    [ -t 0 ] || return 0
    ask_yn "delete branch '$branch'?" || return 0
    git branch -d "$branch" && return 0
    ask_yn "branch '$branch' is not fully merged, force delete?" || return 0
    git branch -D "$branch" || exit 1
}

# Asks a question, waits for 'y' or 'n' (a single key, no Enter).
ask_yn() {
    local key
    while true; do
        read -r -n 1 -p "$1 [y/n] " key
        echo
        case "$key" in
            y|Y) return 0 ;;
            n|N) return 1 ;;
        esac
    done
}

# --- Entry point ------------------------------------------------------------

git rev-parse --git-dir >/dev/null 2>&1 || die "not a git repository"

case "${1:-}" in
    "")            cmd_list ;;
    add)           shift; cmd_add "$@" ;;
    remove|rm)     shift; cmd_remove "$@" ;;
    -h|--help|help) usage ;;
    *)             usage; exit 1 ;;
esac
