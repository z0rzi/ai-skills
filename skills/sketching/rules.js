// The script of a screen or a table, for the rule being decided: it runs again each time the owner types.

// A field the owner types in, named `name`, with the words it is drawn with.
function fieldOf(name, words) {
  var input = el('input');
  input.name = name;
  input.defaultValue = words;
  return input;
}

// The number `words` are in `language`, "en" or "fr", and how it is written: "1 240,50 €", "-$1,240.50",
// "800 € / month", "3 days". Its value is NaN if they are not one.
function readNumber(words, language) {
  var [, sign, before, digits, after] =
    words.trim().match(/^(-?)([$€£]?\s*)(-?\d(?:[\d\s,]*\d)?(?:\.\d+)?)(\s*(?:[€$£%]\D*|[^\d\s]*))$/) || [, '', '', 'none', ''];
  digits = digits.replace(/\s/g, '');
  // In English, a comma is in front of each three digits. One that is not is in front of the decimals.
  var thousands = language === 'en' && /^-?[1-9]\d{0,2}(,\d{3})+(\.|$)/.test(digits);
  digits = thousands ? digits.replace(/,/g, '') : digits.replace(',', '.');
  return { value: Number(sign + digits), before: before, decimals: (digits.split('.')[1] || '').length, after: after };
}

// `value` written like the number `drawn`, with its unit and at least its decimals.
function formatNumber(value, drawn, language) {
  var digits = value.toLocaleString(language, {
    minimumFractionDigits: drawn.decimals, maximumFractionDigits: Math.max(drawn.decimals, 2), signDisplay: 'negative',
  });
  return digits.replace(/^-?/, function (sign) { return sign + drawn.before; }) + drawn.after;
}

function textUnder(line) {
  return line.under.map(function (under) { return under.text + '\n' + textUnder(under); }).join('');
}

// `field` in the script has the fields of `part`, a screen or a table, by name. Those it writes are its results.
function followRule(part, script) {
  linesUnder(script);
  var language = script.rest;
  if (!['en', 'fr'].includes(language)) throw new Error('"script fr" or "script en", for how its numbers are written');
  // Each result has the number written in it, which its field only shows rounded, or undefined.
  var rule = new Function('field', '"use strict";\n' + textUnder(script)), results = new Map();
  var field = new Proxy({}, {
    get: function (_, name) {
      var input = inputOf(name);
      return results.get(input) ?? valueOf(input);
    },
    set: function (_, name, value) {
      if (/NaN|Infinity|undefined/.test(value)) throw new Error(name + ' would be ' + value);
      var input = inputOf(name), number = typeof value === 'number' ? value : undefined;
      input.readOnly = true;
      input.value = number === undefined ? value : formatNumber(number, readNumber(input.defaultValue, language), language);
      results.set(input, number);
      return true;
    },
  });
  // The field `name`. Two rows of a table may have one first cell, and so two fields of one name.
  function inputOf(name) {
    var inputs = $$('input', part), named = inputs.filter(function (input) { return input.name === name; });
    if (named.length > 1) throw new Error('two fields ' + name);
    if (!named.length) throw new Error('no field ' + name + ', only: ' + inputs.map(function (other) { return other.name; }).join(', '));
    return named[0];
  }
  // The number in a field, or its words. An empty field is 0, unless it was drawn with words.
  function valueOf(input) {
    var { value } = readNumber(input.value, language), drawn = input.defaultValue.trim();
    if (!isNaN(value)) return value;
    var forWords = drawn && isNaN(readNumber(drawn, language).value);
    if (!input.value.trim()) return forWords ? '' : 0;
    if (drawn && !forWords) throw new Error(input.name + ' is not a number');
    return input.value;
  }
  rule(field);
  part.addEventListener('input', function () {
    results.forEach(function (_, input) {
      input.value = input.defaultValue;
      results.set(input, undefined);
    });
    try {
      rule(field);
    } catch (e) {
      // The owner is in the middle of typing, or typed what the rule does not take.
      results.forEach(function (_, input) { input.value = ''; });
    }
  });
}
