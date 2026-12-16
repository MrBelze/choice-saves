Evidence for T112 (Evaluate ChoiceScript expressions), v1.3

Date: 2026-12-16. Claude Code (Opus) compared `choicesaves/expression.py` with the game's own JavaScript on the `m27-current-page` branch, before the T112 commit.

## Method

Node.js 22.22.1 (V8 12.4) loaded `deploy/util.js` and `deploy/scene.js` from Lords of Infinity's `resources/app.asar` into a `vm` context. For each expression, the script below made a `Scene` with the test's temps, stats, scene name and 0-based line, and ran the game's `evaluateExpr(tokenizeExpr(expr))`. It removed the `scene line N: ` prefix from error messages, as `expression.py` does. A Python script ran the same expressions through `expression.evaluate` and compared the value and its type, or the error message. Numbers compared as JavaScript prints them, so equal text means the same number.

```js
const vm = require("vm"), fs = require("fs");
const dir = process.argv[2];  // folder with util.js and scene.js copied from app.asar
const ctx = { console };
vm.createContext(ctx);
for (const f of ["util.js", "scene.js"]) vm.runInContext(fs.readFileSync(`${dir}/${f}`, "utf8"), ctx);
const Scene = vm.runInContext("Scene", ctx);
const out = JSON.parse(fs.readFileSync(0, "utf8")).map(({ expr, temps, stats, scene, line }) => {
  const s = Object.create(Scene.prototype);
  Object.assign(s, { name: scene, lineNum: line, temps, stats });
  try {
    const v = s.evaluateExpr(s.tokenizeExpr(expr));
    return typeof v === "number" ? { type: "number", text: String(v), neg0: Object.is(v, -0) } : { type: typeof v, value: v };
  } catch (e) {
    return { error: String(e.message).replace(/^(\S+ )?line \d+: /, "") };
  }
});
process.stdout.write(JSON.stringify(out));
```

The five installed games have the same `Scene.tokens`, `Scene.operators`, `functions`, `getVar`, `evaluateExpr`, `evaluateValueToken`, `replaceVariables`, `num` and `bool` (same MD5 of each). The games run Electron 20.1.3 (Chrome 104), not Node 22. The two engines follow the same ECMAScript rules for everything compared here except `Math.pow` and `Math.log`, whose last digit each engine chooses.

## Results

| Check | Result |
|---|---|
| The 159 expressions in `VALUES` and `ERRORS` of `tests/test_expression.py` | The game gives every value and message the tests expect. The first run found 5 wrong test expectations, not evaluator bugs. For example, `"4.0" = 4` is false, because the game keeps the number `4` as the text `"4"`. |
| 30,000 random expressions, three runs, without `timestamp()` | 29,971, 29,981 and 29,977 agree. Every difference is the last digit of a `^` with a fractional exponent or of `log()`, for example `2 ^ 1.5` is `2.82842712474619` in the game and `2.8284271247461903` in Python. |
| 30,000 random expressions with `timestamp()` | 29,442 of 29,586 agree; Python gave Unknown for 414. Every difference involves `^`, `log()` or `timestamp()` of a text that is not an ISO date with a time zone, which Python reports as Unknown. |
| Unknown values, three runs of about 2,600 random expressions that read an Unknown `roll` | Python decided 1,476, 1,402 and 1,491 of them without `roll`. For each, the game ran with 16 values of `roll` (numbers, texts and booleans). No decision was wrong: when Python gave a value, the game gave that value or stopped with an error; when Python gave an error, the game stopped with an error for every value. |

In 50, 48 and 60 of the error decisions, the game gives a different message for every value of `roll`. This happens when `roll` is used where no value works, as in `word[roll or x]`, where no `word_true` or `word_false` exists. The game then stops at that earlier point.

The first Unknown run found one wrong decision: `log("true" or (empty # roll))` gave 0, but the game always stops, because it evaluates both sides of `or` first. The fix runs the game's checks on the known operands of an operator whose other operand is Unknown.

## Known gaps

- `^` and `log()` use Python's `math.pow` and `math.log`, which can differ from the game's engine in the last of 17 digits. No installed game uses `^` or `log()` (survey of all five on 2026-12-16).
- `timestamp()` gives Unknown for any text other than an ISO date (`2013-07-01`) or an ISO date and time with `Z` or an offset, because the game reads other dates in the device's time zone. No installed game uses `timestamp()`.
- After an Unknown, an error message can differ from the game's, as described under Results.
