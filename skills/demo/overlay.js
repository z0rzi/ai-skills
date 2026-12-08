// Playwright snippet for browser_run_code_unsafe({ filename }): installs the demo overlay
// in the current page and reinstalls it on every reload (addInitScript).
async page => {
  const boot = () => {
    const install = () => {
      if (window.__demo) return 'already installed';

      const css = document.createElement('style');
      css.id = 'demo-css';
      css.textContent = `
    #demo-layer{position:fixed;inset:0;z-index:2147483646;pointer-events:none}
    #demo-panel{position:fixed;bottom:20px;right:20px;width:440px;max-height:70vh;overflow:auto;background:#1e2433;color:#eef;
      font:14px/1.45 system-ui,sans-serif;border-radius:10px;box-shadow:0 8px 30px rgba(0,0,0,.45);border-left:6px solid #f5a623;
      padding:14px 16px;pointer-events:none;transition:box-shadow .3s}
    #demo-panel.left{right:auto;left:20px}
    #demo-panel.waiting{box-shadow:0 0 0 3px #f5a623,0 8px 30px rgba(0,0,0,.45)}
    #demo-panel .st{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:#f5a623;font-weight:700;padding-right:28px}
    #demo-panel h3{margin:4px 0 8px;font-size:17px;color:#fff}
    #demo-panel p{margin:0 0 6px}
    #demo-panel .av{background:#3a2430;border-radius:6px;padding:6px 8px;margin:6px 0}
    #demo-panel .ap{background:#1f3a2c;border-radius:6px;padding:6px 8px;margin:6px 0}
    #demo-panel .warn{background:#4a3a14;border-radius:6px;padding:6px 8px;margin:6px 0}
    #demo-panel code{background:#0006;padding:0 4px;border-radius:3px;color:#ffd38a}
    #demo-panel .ft{display:flex;gap:8px;margin-top:10px;align-items:center}
    #demo-panel button{pointer-events:auto;border:0;border-radius:6px;padding:8px 12px;font-weight:700;cursor:pointer}
    #demo-panel button:disabled{opacity:.35;cursor:default}
    #demo-panel .next{flex:1;background:#f5a623;color:#1e2433}
    #demo-panel .stop{background:#4b5266;color:#eef}
    #demo-panel .move{position:absolute;top:8px;right:10px;padding:2px 7px;background:#0000;color:#99a;font-weight:400}
    #demo-panel .busy{flex:1;color:#99a;font-size:12px}
    .demo-box{position:fixed;pointer-events:none;border-radius:6px}
    .demo-box.focus{border:3px solid #f5a623;box-shadow:0 0 0 4px rgba(245,166,35,.25)}
    .demo-box.gone{border:3px dashed #c0392b;background:repeating-linear-gradient(45deg,rgba(253,236,234,.92),rgba(253,236,234,.92) 12px,rgba(255,255,255,.92) 12px,rgba(255,255,255,.92) 24px);
      display:flex;align-items:center;justify-content:center;text-align:center;color:#c0392b;font:600 14px system-ui;padding:6px}
    .demo-box.focus>span{position:absolute;top:-24px;left:-3px;background:#f5a623;color:#1e2433;font:700 12px system-ui;
      padding:2px 7px;border-radius:4px 4px 4px 0;white-space:nowrap}`;
      document.head.appendChild(css);

      const layer = document.createElement('div');
      layer.id = 'demo-layer';
      const boxes = document.createElement('div');
      const panel = document.createElement('div');
      panel.id = 'demo-panel';
      panel.style.display = 'none';
      layer.append(boxes, panel);
      document.body.appendChild(layer);

      const labels = { next: 'Continuer ▶', stop: 'Arrêter', busy: "⏳ l'agent travaille…" };
      let targets = [];
      let answer = null;
      let resolver = null;

      /** Target element: an Element, `text:<text>` (the smallest visible element containing it) or a CSS selector. */
      const find = t => {
        if (t instanceof Element) return t;
        if (t.startsWith('text:')) {
          const txt = t.slice(5);
          const hits = [...document.querySelectorAll('body *')].filter(
            e => !layer.contains(e) && e.getClientRects().length && e.textContent.includes(txt),
          );
          return hits.find(e => ![...e.children].some(c => c.textContent.includes(txt))) || null;
        }
        return document.querySelector(t);
      };

      // Viewport coordinates + position fixed: also follows apps that scroll an inner container.
      const draw = () => {
        boxes.replaceChildren();
        for (const { sel, label, kind = 'focus', below } of targets) {
          const el = find(sel);
          if (!el) continue;
          const r = el.getBoundingClientRect();
          if (!r.width && !r.height) continue;
          const b = document.createElement('div');
          b.className = `demo-box ${kind}`;
          const top = kind === 'gone' && below ? r.bottom + 8 : r.top - 6;
          const height = kind === 'gone' && below ? below : r.height + 12;
          Object.assign(b.style, {
            left: `${r.left - 6}px`,
            top: `${top}px`,
            width: `${r.width + 12}px`,
            height: `${height}px`,
          });
          if (label) {
            const s = document.createElement('span');
            s.textContent = label;
            b.appendChild(s);
          }
          boxes.appendChild(b);
        }
      };
      const timer = setInterval(draw, 250);

      const footer = () => {
        const ft = document.createElement('div');
        ft.className = 'ft';
        const waiting = !!resolver;
        panel.classList.toggle('waiting', waiting);
        if (waiting) {
          for (const [cls, v] of [
            ['next', 'continue'],
            ['stop', 'stop'],
          ]) {
            const btn = document.createElement('button');
            btn.className = cls;
            btn.textContent = labels[cls];
            btn.onclick = () => reply(v);
            ft.appendChild(btn);
          }
        } else {
          const s = document.createElement('span');
          s.className = 'busy';
          s.textContent = labels.busy;
          ft.appendChild(s);
        }
        panel.querySelector('.ft')?.remove();
        panel.appendChild(ft);
      };

      const reply = v => {
        if (resolver) {
          const r = resolver;
          resolver = null;
          r(v);
        } else {
          answer = v;
        }
        footer();
      };

      window.__demo = {
        labels,
        /** Shows a step: `hl` = [{ sel, label?, kind?: 'focus' | 'gone', below?: px }]. */
        show({ step = '', title = '', html = '', hl = [] }) {
          panel.style.display = 'block';
          panel.innerHTML = `<button class="move" title="Déplacer">⇆</button><div class="st">${step}</div><h3>${title}</h3>${html}`;
          panel.querySelector('.move').onclick = () => panel.classList.toggle('left');
          panel.scrollTop = 0;
          targets = hl.map(h => (typeof h === 'string' ? { sel: h } : h));
          draw();
          footer();
          return 'ok';
        },
        /** Waits for a click: 'continue' | 'stop' | 'timeout'. A click made between two waits is kept for the next one. */
        wait(ms = 100000) {
          if (answer) {
            const v = answer;
            answer = null;
            return Promise.resolve(v);
          }
          return new Promise(res => {
            resolver = res;
            footer();
            setTimeout(() => {
              if (resolver === res) {
                resolver = null;
                footer();
                res('timeout');
              }
            }, ms);
          });
        },
        /** Scrolls to the element, whichever container scrolls. */
        focus(sel) {
          const el = find(sel);
          el?.scrollIntoView({ block: 'center', behavior: 'smooth' });
          return !!el;
        },
        hide() {
          panel.style.display = 'none';
          targets = [];
          draw();
          return 'ok';
        },
        remove() {
          clearInterval(timer);
          layer.remove();
          css.remove();
          delete window.__demo;
          return 'ok';
        },
      };
      return 'ok';
    };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install);
    else return install();
  };
  await page.addInitScript(boot);
  return await page.evaluate(boot);
}
