"""Evaluate ChoiceScript expressions with a save's values, as the game does.

The rules follow the game's deploy/scene.js: Scene.tokens, Scene.operators and
Scene.prototype.tokenizeExpr, evaluateExpr, evaluateValueToken, functions,
autobalance, getVar and replaceVariables, with num and bool from deploy/util.js.
All five installed games have the same code for these (checked 2026-12-16).

Values are JavaScript values in Python form: a number is an int or a float, never
a bool; text is a str; a boolean is a bool. A number written in an expression
stays text, as in the game: `5` gives "5", which is why saves hold numbers such
as "4". Operators turn text into numbers as the game does, and turn numbers into
text with JavaScript's formatting.

A value the app cannot know is an Unknown. getVar gives one for a name the game
works out from the device, the store or the clock; timestamp() gives one for a
date whose value depends on the device's time zone; and a caller can put one in
temps or stats. An Unknown stands for a value the game can use where it appears,
so using it raises no error. An expression that needs an Unknown gives that
Unknown, after the checks the game makes on the other, known values. As in the
game, `and` and `or` do not need their right side when the left one decides.

Where the game would stop with an error, the evaluator raises ExpressionError
with the game's message, without the game's "scene line N:" prefix.

`^` and log() use Python's math library. The game's JavaScript engine can give a
result that differs from it in the last of 17 digits.

This module works on expression text and values only; it never touches files.
"""

from __future__ import annotations

import calendar
import math
import re
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

# JavaScript's \s: what the game's WHITESPACE token and trims skip
_JS_SPACE = (
    "\t\n\v\f\r \u00a0\u1680"
    + "".join(map(chr, range(0x2000, 0x200B)))
    + "\u2028\u2029\u202f\u205f\u3000\ufeff"
)
_SPACE = f"[{_JS_SPACE}]"
# Scene.tokens in the game's order. STRING has no pattern: _string_end finds its end.
_TOKENS = [
    (name, re.compile(pattern, re.A) if pattern else None)
    for name, pattern in (
        ("OPEN_PARENTHESIS", r"\("),
        ("CLOSE_PARENTHESIS", r"\)"),
        ("OPEN_CURLY", r"\{"),
        ("CLOSE_CURLY", r"\}"),
        ("OPEN_SQUARE", r"\["),
        ("CLOSE_SQUARE", r"\]"),
        ("FUNCTION", rf"(?:not|round|timestamp|log|length|auto){_SPACE}*\("),
        ("NUMBER", r"\d+(?:\.\d+)?\b"),
        ("STRING", None),
        ("CURLY_QUOTE", "[\u201c\u201d]"),
        ("WHITESPACE", f"{_SPACE}+"),
        ("NAMED_OPERATOR", r"(?:and|or|modulo)\b"),
        ("VAR", r"\w+"),
        ("FAIRMATH", r"%[+\-]"),
        ("OPERATOR", r"[+\-*/&%^#]"),
        ("INEQUALITY", r"[!<>]=?"),
        ("EQUALITY", r"="),
        ("COMMA", r","),
    )
]
_DECIMAL = r"[+-]?(?:Infinity|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)"
_DECIMAL_RE = re.compile(_DECIMAL, re.A)
_STRING_NUMBER_RE = re.compile(rf"{_DECIMAL}|0[xX][0-9a-fA-F]+|0[oO][0-7]+|0[bB][01]+", re.A)
_ESCAPE_RE = re.compile("\\\\([^\n\r\u2028\u2029])")
_REPLACER_RE = re.compile(r"([$@](!?!?)\{)")
_ISO_DATE_RE = re.compile(r"(\d{4})(?:-(\d\d)(?:-(\d\d))?)?", re.A)
_ISO_DATE_TIME_RE = re.compile(
    r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)(?::(\d\d)(?:\.(\d{3}))?)?(Z|[+-]\d\d:\d\d)", re.A
)
_MAX_SAFE = 2**53

# getVar names whose value the game gives without a save
_FIXED = {"choice_subscribe_allowed": True, "choice_randomtest": False, "choice_quicktest": False}
_DEVICE = "depends on the device or the store"
# getVar names whose value the app cannot know, and why
_UNKNOWABLE = {
    name: _DEVICE
    for name in (
        "choice_register_allowed",
        "choice_registered",
        "choice_is_web",
        "choice_is_steam",
        "choice_is_steam_deck",
        "choice_is_ios_app",
        "choice_is_ipad_app",
        "choice_is_android_app",
        "choice_is_omnibus_app",
        "choice_is_amazon_app",
        "choice_is_advertising_supported",
        "choice_is_trial",
        "choice_release_date",
        "choice_prerelease",
        "choice_kindle",
        "choice_restore_purchases_allowed",
        "choice_save_allowed",
        "choice_nightmode",
    )
} | {"choice_time_stamp": "depends on the clock"}


class ExpressionError(ValueError):
    """The game would stop with this error."""


@dataclass(frozen=True)
class Unknown:
    """A value the app cannot know. A walk reports it as "needs <name>, which <why>"."""

    name: str  # the variable, or the call, that gives it
    why: str  # for example "depends on the clock" or "is random (line 80)"


@dataclass(frozen=True)
class Token:
    name: str  # a Scene.tokens name, such as "VAR" or "OPERATOR"
    value: str  # the text it matched
    pos: int  # where it ends in UTF-16 units, as the game's error messages give it
    func: str | None = None  # a FUNCTION token's function name


@dataclass
class Scope:
    """Where an expression runs: the values the game looks names up in, and its place."""

    temps: dict = field(default_factory=dict)
    stats: dict = field(default_factory=dict)
    scene: str = ""  # choice_scene, and the scene auto() reads its stat for
    line: int = 0  # the 0-based index of the line, as choice_linenum gives it


def evaluate(expr: str, scope: Scope) -> object:
    """The value of `expr` as Scene.prototype.evaluateExpr gives it, or an Unknown.
    Raises ExpressionError."""
    return evaluate_tokens(tokenize(expr), scope)


def evaluate_tokens(tokens: list[Token], scope: Scope) -> object:
    """The value of a whole token list, as evaluate gives it."""
    return _expression(deque(tokens), scope)


def tokenize(expr: str) -> list[Token]:
    """The tokens of `expr` without whitespace, as Scene.prototype.tokenizeExpr gives
    them. Raises ExpressionError."""
    tokens: list[Token] = []
    start = pos = 0
    while start < len(expr):
        name, end = _next_token(expr, start)
        value = expr[start:end]
        pos += len(_utf16(value)) // 2
        if name == "CURLY_QUOTE":
            raise ExpressionError(
                f'Invalid use of curly smart quote: {value}\nUse straight quotes " instead'
            )
        if name != "WHITESPACE":
            func = re.match(r"\w+", value).group() if name == "FUNCTION" else None
            tokens.append(Token(name, value, pos, func))
        start = end
    return tokens


def variable_names(expr: str) -> list[str]:
    """The variables `expr` reads, lowercased, in order, as tokenize finds them, but
    without its errors: an unclosed string runs to the end, and a character that starts
    no token is passed over."""
    names: list[str] = []
    start = 0
    while start < len(expr):
        try:
            name, end = _next_token(expr, start)
        except ExpressionError:
            if expr[start] == '"':
                break
            start += 1
            continue
        word = expr[start:end].lower()
        if name == "VAR" and word not in ("true", "false"):
            names.append(word)
        start = end
    return names


def _next_token(expr: str, start: int) -> tuple[str, int]:
    """The name and end of the token at `start`: the first of Scene.tokens that matches."""
    for name, pattern in _TOKENS:
        if pattern is None:
            end = _string_end(expr, start)
        else:
            m = pattern.match(expr, start)
            end = m.end() if m else None
        if end is not None:
            return name, end
    rest = expr[start:]
    raise ExpressionError(f"Invalid expression, couldn't extract another token: {rest}")


def _string_end(expr: str, start: int) -> int | None:
    """The end of the STRING token at `start`, or None when there is none."""
    if expr[start] != '"':
        return None
    i = start + 1
    while i < len(expr):
        if expr[i] == "\\":
            i += 1
        elif expr[i] == '"':
            return i + 1
        i += 1
    rest = expr[start:]
    raise ExpressionError(f"Invalid string, open quote with no close quote: {rest}")


def _expression(stack: deque[Token], scope: Scope, closing: str | None = None) -> object:
    """Scene.prototype.evaluateExpr: one value, or two values and an operator."""
    if not stack:
        raise ExpressionError("no expression specified")
    value1 = evaluate_value(stack.popleft(), stack, scope)
    if not stack:
        if closing:
            raise ExpressionError(f"Invalid expression, expected {closing}")
        return value1
    token = stack.popleft()
    if closing and token.name == closing:
        return value1
    operator = _OPERATORS.get(token.value)
    if operator is None:
        expected = f" or {closing}" if closing else ""
        raise ExpressionError(
            f"Invalid expression at char {token.pos}, expected OPERATOR{expected}, "
            f"was: {token.name} [{token.value}]"
        )
    if not stack:
        raise ExpressionError(
            f"Invalid expression at char {token.pos}, expected something after a {token.value}"
        )
    if stack[0].func == "auto":
        value2 = _autobalance(stack, token, scope)
    else:
        value2 = evaluate_value(stack.popleft(), stack, scope)
    result = _apply(token.value, operator, value1, value2)
    if closing:
        if not stack:
            raise ExpressionError(f"Invalid expression, expected {closing}")
        token = stack.popleft()
        if token.name == closing:
            return result
        raise ExpressionError(
            f"Invalid expression at char {token.pos}, expected {closing}, "
            f"was: {token.name} [{token.value}]"
        )
    if stack:
        token = stack.popleft()
        raise ExpressionError(
            f"Invalid expression at char {token.pos}, expected no more tokens, "
            f"found: {token.name} [{token.value}]"
        )
    return result


def _apply(op: str, operator: Callable, value1: object, value2: object) -> object:
    if op in ("and", "or") and not isinstance(value1, Unknown):
        # the game's `bool(v1) && bool(v2)` and `bool(v1) || bool(v2)`
        first = boolean(value1)
        if first == (op == "or"):
            return first
        return value2 if isinstance(value2, Unknown) else boolean(value2)
    unknown = next((v for v in (value1, value2) if isinstance(v, Unknown)), None)
    if unknown is None:
        return operator(value1, value2)
    for index, check in _CHECKS.get(op, ()):
        if not isinstance(known := (value1, value2)[index], Unknown):
            check(known)
    return unknown


def evaluate_value(token: Token, stack: deque[Token], scope: Scope) -> object:
    """Scene.prototype.evaluateValueToken: a token's value, taking what follows it."""
    if token.name == "OPEN_PARENTHESIS":
        return _expression(stack, scope, "CLOSE_PARENTHESIS")
    if token.name == "OPEN_CURLY":
        name = _expression(stack, scope, "CLOSE_CURLY")
        return name if isinstance(name, Unknown) else get_var(name, scope)
    if token.name == "FUNCTION":
        value = _expression(stack, scope, "CLOSE_PARENTHESIS")
        if token.func == "auto":
            raise ExpressionError("Invalid expression, auto() must come after a < or > symbol")
        return value if isinstance(value, Unknown) else _FUNCTIONS[token.func](value)
    if token.name == "NUMBER":
        return token.value
    if token.name == "STRING":
        return replace_variables(_ESCAPE_RE.sub(r"\1", token.value[1:-1]), scope)
    if token.name == "VAR":
        name = token.value
        unknown = None
        while stack and stack[0].name == "OPEN_SQUARE":
            stack.popleft()
            index = _expression(stack, scope, "CLOSE_SQUARE")
            if isinstance(index, Unknown):
                unknown = unknown or index
            else:
                name += "_" + text(index)
        return unknown or get_var(name, scope)
    raise ExpressionError(
        f"Invalid expression at char {token.pos}, expected NUMBER, STRING, VAR or "
        f"PARENTHETICAL, was: {token.name} [{token.value}]"
    )


def _autobalance(stack: deque[Token], operator: Token, scope: Scope) -> object:
    """Scene.prototype.autobalance: the saved auto_<scene>_<id> stat, or 50."""
    if operator.name != "INEQUALITY":
        raise ExpressionError("Invalid expression, auto() must come after a < or > symbol")
    stack.popleft()
    if (
        len(stack) < 4
        or stack[0].name != "NUMBER"
        or stack[1].name != "COMMA"
        or stack[2].name not in ("VAR", "NUMBER")
        or stack[3].name != "CLOSE_PARENTHESIS"
    ):
        raise ExpressionError("Invalid expression, auto() requires (percentage, id)")
    rate_text = stack.popleft().value
    rate = _parse_float(rate_text)
    if math.isnan(rate) or rate < 1 or rate > 99:
        raise ExpressionError(
            f"the first auto() parameter should be a number between 1 and 99: {rate_text}"
        )
    stack.popleft()
    key = f"auto_{scope.scene}_{stack.popleft().value}"
    stack.popleft()
    return scope.stats[key] if key in scope.stats else 50


def get_var(name: object, scope: Scope) -> object:
    """Scene.prototype.getVar: the value of the variable `name`, looked up in
    lowercase, first in temps and then in stats. Raises ExpressionError."""
    variable = text(name).lower()
    number = _string_number(variable)
    if variable and not math.isnan(number) and _number_text(number) == variable:
        return _number(number)
    if variable in ("true", "false"):
        return variable == "true"
    if variable in _FIXED:
        return _FIXED[variable]
    if variable in _UNKNOWABLE:
        return Unknown(variable, _UNKNOWABLE[variable])
    if variable == "choice_linenum":
        return scope.line
    if variable == "choice_scene":
        return scope.scene
    if variable == "choice_title" and "choice_title" not in scope.stats:
        raise ExpressionError("This game is missing a *title command")
    if variable.startswith("choice_saved_checkpoint"):
        value = scope.stats.get(variable)
        return value if isinstance(value, Unknown) else truthy(value)
    for values in (scope.temps, scope.stats):
        if variable in values:
            if values[variable] is None:
                raise ExpressionError(f"Variable '{variable}' exists but has no value")
            return values[variable]
    if variable == "implicit_control_flow":
        return False
    raise ExpressionError(f"Non-existent variable '{variable}'")


def replace_variables(line: str, scope: Scope) -> str | Unknown:
    """Scene.prototype.replaceVariables: `line` with each ${...} and @{...} replaced.
    Raises ExpressionError."""
    output: list[str] = []
    unknown: Unknown | None = None
    index = 0
    while m := _REPLACER_RE.search(line, index):
        output.append(line[index : m.start()])
        opening, capitalize, letter = m.group(1), m.group(2), m.start() + 1
        closing = closing_bracket(line, m.end())
        if closing is None:
            raise ExpressionError(f"invalid {opening}}} variable substitution at letter {letter}")
        body = line[m.end() : closing]
        if opening[0] == "$":
            value = evaluate(body, scope)
        else:
            value = _multireplace(body, scope, f"invalid {opening}}} at letter {letter}")
        index = closing + 1
        if isinstance(value, Unknown):
            unknown = unknown or value
            continue
        value = text(value)
        if capitalize == "!":
            value = value[:1].upper() + value[1:]
        elif capitalize == "!!":
            value = value.upper()
        output.append(value)
    if unknown:
        return unknown
    output.append(line[index:])
    return "".join(output)


def closing_bracket(line: str, start: int, pair: str = "{}") -> int | None:
    """Index of the bracket that closes one opened just before line[start], counting
    nested pairs as the game's matchBracket does; None when none closes it."""
    depth = 0
    for i in range(start, len(line)):
        if line[i] == pair[0]:
            depth += 1
        elif line[i] == pair[1]:
            if not depth:
                return i
            depth -= 1
    return None


def _multireplace(body: str, scope: Scope, where: str) -> object:
    """The option an @{...} picks: `(expression) a|b|...` or `name a|b|...`."""
    if re.match(f"{_SPACE}*\\(", body):
        closing = closing_bracket(body, 1, "()")  # from 1, as the game counts
        if closing is None:
            raise ExpressionError(f"{where}; missing closing parenthesis )")
        if body[closing + 1 : closing + 2] != " ":
            raise ExpressionError(
                f"{where}; there should be a space after the closing parenthesis )"
            )
        expr, options = body[1:closing], body[closing + 2 :].split("|")
    else:
        if not re.match(f"[^{_JS_SPACE}]+ ", body):
            raise ExpressionError(f"{where}; there should be a space after the first word")
        expr, _, rest = body.partition(" ")
        options = rest.split("|")
    if len(options) < 2:
        raise ExpressionError(f"{where}; there should be at least one pipe | to separate options")
    value = evaluate(expr, scope)
    if isinstance(value, Unknown):
        return value
    if isinstance(value, bool) or re.fullmatch("true|false", text(value), re.I):
        value = 1 if boolean(value) else 2
    number = num(value)
    shown = f"{where}; '{expr}' is equal to {_number_text(number)}"
    if _int32(number) != number:
        raise ExpressionError(f"{shown} which is not a whole integer number")
    if number < 1:
        raise ExpressionError(f"{shown} which is not a positive number")
    if number > len(options):
        raise ExpressionError(f"{shown} but there are only {len(options)} options")
    return replace_variables(options[int(number) - 1], scope)


# Conversions, as JavaScript and the game's util.js do them


def text(value: object) -> str:
    """JavaScript's String(value) for a value from a save or an expression."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return _number_text(value)
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return ",".join("" if item is None else text(item) for item in value)
    if isinstance(value, dict):
        return "[object Object]"
    raise TypeError(f"not a value from a save: {value!r}")


def _number_text(x: int | float) -> str:
    """JavaScript's Number.prototype.toString(): the shortest digits that give x back."""
    try:
        x = float(x)
    except OverflowError:  # an int too large for a float, as JSON.parse reads it
        x = math.inf if x > 0 else -math.inf
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if x == 0:
        return "0"
    mantissa, _, exponent = repr(abs(x)).partition("e")
    whole, _, fraction = mantissa.partition(".")
    digits = (whole + fraction).lstrip("0")
    point = len(whole) + int(exponent or 0) - (len(whole + fraction) - len(digits))
    digits = digits.rstrip("0")
    k = len(digits)
    if k <= point <= 21:
        body = digits + "0" * (point - k)
    elif 0 < point <= 21:
        body = digits[:point] + "." + digits[point:]
    elif -6 < point <= 0:
        body = "0." + "0" * -point + digits
    else:
        e = point - 1
        body = digits[0] + ("." + digits[1:] if k > 1 else "") + f"e{'+' if e > 0 else '-'}{abs(e)}"
    return ("-" if x < 0 else "") + body


def _number(x: float) -> int | float:
    """A JavaScript number in Python form: an int when it is a whole number that
    a float holds exactly, other than -0."""
    if x.is_integer() and abs(x) < _MAX_SAFE and not (x == 0 and math.copysign(1, x) < 0):
        return int(x)
    return x


def _string_number(s: str) -> float:
    """JavaScript's Number(s) for text."""
    s = s.strip(_JS_SPACE)
    if not s:
        return 0.0
    if not _STRING_NUMBER_RE.fullmatch(s):
        return math.nan
    if s[:2].lower() in ("0x", "0o", "0b"):
        try:
            return float(int(s, 0))
        except OverflowError:
            return math.inf
    return float(s)


def to_number(value: object) -> float:
    """JavaScript's Number(value), as `value*1` gives it."""
    if value is None:
        return 0.0
    if isinstance(value, bool | int | float):
        return float(value)
    return _string_number(text(value))


def _parse_float(value: object) -> float:
    """JavaScript's parseFloat(value): the number at the start of its text."""
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    m = _DECIMAL_RE.match(text(value).lstrip(_JS_SPACE))
    return float(m.group()) if m else math.nan


def num(value: object) -> float:
    """The game's num(): a value as a number. Raises ExpressionError."""
    x = _parse_float(value)
    if math.isnan(x):
        raise ExpressionError(f"Not a number: {text(value)}")
    if math.isinf(x):
        raise ExpressionError(f"Not finite {text(value)}")
    return x


def boolean(value: object) -> bool:
    """The game's bool(): true, false, "true" or "false". Raises ExpressionError."""
    if isinstance(value, bool):
        return value
    if value in ("true", "false"):
        return value == "true"
    raise ExpressionError(f"Neither true nor false: {text(value)}")


def truthy(value: object) -> bool:
    if isinstance(value, float) and math.isnan(value):
        return False
    return value not in (None, False, 0, "")


def _loose_equal(a: object, b: object) -> bool:
    """JavaScript's a == b for values from saves and expressions."""
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, list | dict) and isinstance(b, list | dict):
        return a is b
    a, b = (_primitive(v) for v in (a, b))
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    return to_number(a) == to_number(b)


def _primitive(value: object) -> object:
    if isinstance(value, bool):
        return int(value)
    return text(value) if isinstance(value, list | dict) else value


def equals(a: object, b: object) -> bool:
    """The game's `=`: JavaScript's a == b, or the same text."""
    return _loose_equal(a, b) or text(a) == text(b)


def _utf16(s: str) -> bytes:
    return s.encode("utf-16-le", "surrogatepass")


def _int32(x: float) -> int:
    """JavaScript's x | 0."""
    if not math.isfinite(x):
        return 0
    n = int(x) % 2**32
    return n - 2**32 if n >= 2**31 else n


# Scene.operators


def _divisor(b: object) -> float:
    divisor = num(b)
    if divisor == 0:
        raise ExpressionError("can't divide by zero")
    return divisor


def _divide(a: object, b: object) -> int | float:
    divisor = _divisor(b)
    return _number(num(a) / divisor)


def _power(a: object, b: object) -> int | float:
    """Math.pow(a, b)."""
    base, exponent = num(a), num(b)
    odd = exponent.is_integer() and exponent % 2 == 1
    try:
        return _number(math.pow(base, exponent))
    except OverflowError:
        return -math.inf if base < 0 and odd else math.inf
    except ValueError:  # a negative base with a fraction, or 0 with a negative exponent
        if base != 0:
            return math.nan
        return -math.inf if math.copysign(1, base) < 0 and odd else math.inf


def _position(b: object) -> float:
    position = num(b)
    if position < 1:
        raise ExpressionError(
            f"There is no character at position {_number_text(position)}; "
            "the position must be greater than or equal to 1."
        )
    return position


def _char_at(a: object, b: object) -> str:
    position = _position(b)
    units = _utf16(text(a))
    if position > len(units) // 2:
        raise ExpressionError(
            f"There is no character at position {_number_text(position)}. "
            f'"{text(a)}" is only {len(units) // 2} characters long.'
        )
    i = int(position - 1) * 2
    return units[i : i + 2].decode("utf-16-le", "surrogatepass")


def _percentile(a: object) -> float:
    v1 = num(a)
    if not 0 <= v1 <= 100:
        raise ExpressionError(f"Can't fairAdd to non-percentile value: {_number_text(v1)}")
    return v1


def _fair_add(a: object, b: object) -> int:
    num(a)
    v2 = num(b)
    v1 = _percentile(a)
    if v2 > 0:
        return min(math.floor(v1 + v2 * ((100 - v1) / 100)), 99)
    return max(math.ceil(v1 - (0 - v2) * (v1 / 100)), 1)


def _fair_subtract(a: object, b: object) -> int:
    v2 = num(b)
    return _fair_add(a, 0 - v2)


def _modulo(a: object, b: object) -> int | float:
    v1, v2 = num(a), num(b)
    return math.nan if v2 == 0 else _number(math.fmod(v1, v2))


_OPERATORS: dict[str, Callable] = {
    "+": lambda a, b: _number(num(a) + num(b)),
    "-": lambda a, b: _number(num(a) - num(b)),
    "*": lambda a, b: _number(num(a) * num(b)),
    "/": _divide,
    "^": _power,
    "&": lambda a, b: text(a) + text(b),
    "#": _char_at,
    "%+": _fair_add,
    "%-": _fair_subtract,
    "=": equals,
    "<": lambda a, b: num(a) < num(b),
    ">": lambda a, b: num(a) > num(b),
    "<=": lambda a, b: num(a) <= num(b),
    ">=": lambda a, b: num(a) >= num(b),
    "!=": lambda a, b: not _loose_equal(a, b),
    "and": lambda a, b: boolean(a) and boolean(b),  # _apply runs these two
    "or": lambda a, b: boolean(a) or boolean(b),
    "modulo": _modulo,
}
# The checks each operator makes, in the game's order, as (operand, check). When an
# operand is unknown, the checks on the other one still run.
_CHECKS: dict[str, list[tuple[int, Callable]]] = {
    **dict.fromkeys(("+", "-", "*", "^", "<", ">", "<=", ">=", "modulo"), [(0, num), (1, num)]),
    "/": [(1, _divisor), (0, num)],
    "%+": [(0, num), (1, num), (0, _percentile)],
    "%-": [(1, num), (0, num), (0, _percentile)],
    "#": [(1, _position)],
}


# Scene.prototype.functions


def _round(value: object) -> int | float:
    x = to_number(value)
    if math.isnan(x):
        raise ExpressionError(f"round() value is not a number: {text(value)}")
    if math.isinf(x) or x == 0:
        return _number(x)
    if -0.5 <= x < 0:
        return -0.0
    rounded = math.floor(x)
    return _number(float(rounded + 1 if x - rounded >= 0.5 else rounded))


def _timestamp(value: object) -> int | float | Unknown:
    """Date.parse(value) / 1000 for the dates that do not depend on the time zone:
    an ISO date, or an ISO date and time with Z or an offset."""
    s = text(value)
    try:
        if m := _ISO_DATE_RE.fullmatch(s):
            year, month, day = int(m[1]), int(m[2] or 1), int(m[3] or 1)
            _check_date(year, month, day)
            return _number(float(calendar.timegm((year, month, day, 0, 0, 0))))
        if m := _ISO_DATE_TIME_RE.fullmatch(s):
            year, month, day, hour, minute = (int(g) for g in m.groups()[:5])
            second, millis = int(m[6] or 0), int(m[7] or 0)
            _check_date(year, month, day)
            if hour > 23 or minute > 59 or second > 59:
                raise ValueError(s)
            offset = 0
            if m[8] != "Z":
                hours, minutes = int(m[8][1:3]), int(m[8][4:6])
                offset = (hours * 60 + minutes) * 60 * (1 if m[8][0] == "+" else -1)
            seconds = calendar.timegm((year, month, day, hour, minute, second)) - offset
            return _number((seconds * 1000 + millis) / 1000)
    except ValueError:
        pass
    return Unknown(f'timestamp("{s}")', "depends on the device's time zone")


def _check_date(year: int, month: int, day: int) -> None:
    if not 1 <= month <= 12 or not 1 <= day <= calendar.monthrange(year, month)[1]:
        raise ValueError(f"{year}-{month}-{day}")


def _log(value: object) -> float:
    x = to_number(value)
    if math.isnan(x):
        raise ExpressionError(f"log() value is not a number: {text(value)}")
    if x < 0:
        return math.nan
    natural = -math.inf if x == 0 else math.log(x)
    return _number(natural / math.log(10))


_FUNCTIONS: dict[str, Callable] = {
    "not": lambda value: not boolean(value),
    "round": _round,
    "timestamp": _timestamp,
    "log": _log,
    "length": lambda value: len(_utf16(text(value))) // 2,
}
