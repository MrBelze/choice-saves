"""The expected values and messages are the game's own. How they were checked against the
game's deploy/scene.js is in docs/evidence/T112-expression-values.md."""

import math

import pytest

from choicesaves.expression import (
    ExpressionError,
    Scope,
    Token,
    Unknown,
    equals,
    evaluate,
    text,
    tokenize,
    variable_names,
)

TEMPS = {
    "time_remain": "4",  # as Lords of Infinity saves it
    "investigate": False,
    "name": "Ana",
    "count": 3,
    "flag": "true",
    "empty": "",
    "nothing": None,
    "emoji": "\U0001f600",
}
STATS = {
    "reyes": "100",
    "intellect": 100,
    "idealism": 69,
    "count": 9,  # the temp of the same name wins
    "lastname": "Westfall",
    "house_title": "westfall",
    "word_1": "a",
    "word_2": "b",
    "auto_chap_1_bal": 30,
    "choice_title": "Test",
    "choice_saved_checkpoint_one": True,
}
SCENE, LINE = "chap_1", 41

# (expression, the game's value). A number written in an expression stays text.
VALUES = [
    # values and names
    ("5", "5"),
    ("2.50", "2.50"),
    ('"a\\"b"', 'a"b'),
    ("time_remain", "4"),
    ("REYES", "100"),
    ("count", 3),
    ("investigate", False),
    ("true", True),
    ('{"reyes"}', "100"),
    ('{"5"}', 5),
    ("word[1]", "a"),
    ("word[count - 1]", "b"),
    ("choice_scene", "chap_1"),
    ("choice_linenum", 41),
    ("choice_subscribe_allowed", True),
    ("choice_randomtest", False),
    ("choice_quicktest", False),
    ("implicit_control_flow", False),
    ("choice_saved_checkpoint_one", True),
    ("choice_saved_checkpoint_two", False),
    ("choice_title", "Test"),
    # + - * / ^ modulo
    ("1 + 2", 3),
    ("time_remain - 1", 3),
    ('"4" + "5"', 9),
    ("0.1 + 0.2", 0.30000000000000004),
    ('"12abc" - 2', 10),
    ('" 7" + 1', 8),
    ("3 * 1.5", 4.5),
    ("7 / 2", 3.5),
    ("1 / 3", 0.3333333333333333),
    ("2 ^ 10", 1024),
    ("2 ^ 0.5", 1.4142135623730951),
    ("10 ^ 400", math.inf),
    ("(0 - 8) ^ (1 / 3)", math.nan),
    ("0 ^ (0 - 1)", math.inf),
    ("7 modulo 3", 1),
    ("(0 - 7) modulo 3", -1),
    ("7.5 modulo 2", 1.5),
    ("7 modulo 0", math.nan),
    # %+ %-
    ("50 %+ 20", 60),
    ("idealism %+ 10", 72),
    ("intellect %+ 10", 99),
    ("reyes %+ 10", 99),
    ("50 %+ 0", 50),
    ("0 %+ 0", 1),
    ("50 %- 20", 40),
    ("idealism %- 10", 63),
    ("1 %- 50", 1),
    # & #
    ("name & 5", "Ana5"),
    ("1 & 2", "12"),
    ("investigate & 1", "false1"),
    ('(1 / 3) & ""', "0.3333333333333333"),
    ('(10 ^ 21) & ""', "1e+21"),
    ('(10 ^ 20) & ""', "100000000000000000000"),
    ('(1 / 10000000) & ""', "1e-7"),
    ('(1 / 1000000) & ""', "0.000001"),
    ("name # 1", "A"),
    ("name # 3", "a"),
    ("name # 1.5", "A"),
    ("12345 # 2", "2"),
    # < > <= >= = !=
    ("reyes >= 45", True),
    ("reyes < 45", False),
    ("time_remain > 3", True),
    ("time_remain <= 4", True),
    ('"10" < "9"', False),
    ("reyes = 100", True),
    ("time_remain = 4", True),
    ('"4.0" = 4', False),
    ('count = "3.0"', True),
    ("flag = true", True),
    ("empty = 0", False),
    ("empty = investigate", True),
    ('name = "ana"', False),
    ('investigate = "false"', True),
    ("flag != true", True),
    ("reyes != 100", False),
    ("empty != 0", True),
    ("empty != investigate", False),
    ('name != "Ana"', False),
    # and or
    ("true and false", False),
    ("investigate or (reyes >= 45)", True),
    ("false and name", False),
    ("true or name", True),
    ("flag and true", True),
    ('"false" or false', False),
    # functions
    ("not(investigate)", True),
    ("not (flag)", False),
    ("round(2.5)", 3),
    ("round(0 - 2.5)", -2),
    ("round(time_remain)", 4),
    ('round("2.5")', 3),
    ("round(empty)", 0),
    ("round(true)", 1),
    ("log(100)", 2),
    ("log(1000)", 2.9999999999999996),
    ("log(0)", -math.inf),
    ("log(0 - 1)", math.nan),
    ("length(name)", 3),
    ("length(12)", 2),
    ("length(1 / 3)", 18),
    ("length(emoji)", 2),
    ("length(investigate)", 5),
    ('timestamp("2013-07-01")', 1372636800),
    ('timestamp("2013-07-01T10:00:00Z")', 1372672800),
    ('timestamp("2013-07-01T10:00:00.500+02:00")', 1372665600.5),
    ("50 < auto(70, bal)", False),
    ("50 < auto(70, other)", False),
    ("50 <= auto(70, other)", True),
    ("50 != auto(70, bal)", True),
    # ${...} and @{...} in strings
    ('"Hello ${name}"', "Hello Ana"),
    ('"$!{empty}x"', "x"),
    ('"$!!{name}"', "ANA"),
    ('"$!{house_title}"', "Westfall"),
    ('"$!!{lastname}" = "$!!{house_title}"', True),
    ('"@{investigate yes|no}"', "no"),
    ('"@{(count - 1) one|two|three}"', "two"),
    ('"@{flag ${name}|none}"', "Ana"),
    ('"${count + 1}"', "4"),
]

# (expression, the game's error message without its "scene line N: " prefix)
ERRORS = [
    ("", "no expression specified"),
    ("1 +", "Invalid expression at char 3, expected something after a +"),
    ("(1 + 2", "Invalid expression, expected CLOSE_PARENTHESIS"),
    ("1 2", "Invalid expression at char 3, expected OPERATOR, was: NUMBER [2]"),
    ("1 + 2 + 3", "Invalid expression at char 7, expected no more tokens, found: OPERATOR [+]"),
    (
        "(1 2)",
        "Invalid expression at char 4, expected OPERATOR or CLOSE_PARENTHESIS, was: NUMBER [2]",
    ),
    ("7 % 2", "Invalid expression at char 3, expected OPERATOR, was: OPERATOR [%]"),
    (
        "+ 1",
        "Invalid expression at char 1, expected NUMBER, STRING, VAR or PARENTHETICAL, "
        "was: OPERATOR [+]",
    ),
    ('"open', 'Invalid string, open quote with no close quote: "open'),
    ("“x”", 'Invalid use of curly smart quote: “\nUse straight quotes " instead'),
    ("1 $ 2", "Invalid expression, couldn't extract another token: $ 2"),
    ("missing", "Non-existent variable 'missing'"),
    ("nothing", "Variable 'nothing' exists but has no value"),
    ("name + 1", "Not a number: Ana"),
    ("investigate + 1", "Not a number: false"),
    ("1 / 0", "can't divide by zero"),
    ("name / 0", "can't divide by zero"),
    ("name < 4", "Not a number: Ana"),
    ("(10 ^ 400) + 1", "Not finite Infinity"),
    ("150 %+ 1", "Can't fairAdd to non-percentile value: 150"),
    ("name # 4", 'There is no character at position 4. "Ana" is only 3 characters long.'),
    (
        "name # 0",
        "There is no character at position 0; the position must be greater than or equal to 1.",
    ),
    ("true and name", "Neither true nor false: Ana"),
    ("1 and true", "Neither true nor false: 1"),
    ("not(name)", "Neither true nor false: Ana"),
    ("round(name)", "round() value is not a number: Ana"),
    ("log(name)", "log() value is not a number: Ana"),
    ("auto(70)", "Invalid expression, auto() must come after a < or > symbol"),
    (
        "auto(70, bal)",
        "Invalid expression at char 8, expected OPERATOR or CLOSE_PARENTHESIS, was: COMMA [,]",
    ),
    ("50 = auto(70, bal)", "Invalid expression, auto() must come after a < or > symbol"),
    ("50 < auto(100, bal)", "the first auto() parameter should be a number between 1 and 99: 100"),
    ("50 < auto(70)", "Invalid expression, auto() requires (percentage, id)"),
    ('"${missing}"', "Non-existent variable 'missing'"),
    ('"${name"', "invalid ${} variable substitution at letter 1"),
    ('"@{name a|b}"', "Not a number: Ana"),
    (
        '"@{count a|b}"',
        "invalid @{} at letter 1; 'count' is equal to 3 but there are only 2 options",
    ),
    ('"@{count}"', "invalid @{} at letter 1; there should be a space after the first word"),
    (
        '"@{count a}"',
        "invalid @{} at letter 1; there should be at least one pipe | to separate options",
    ),
    (
        '"@{(count)a|b}"',
        "invalid @{} at letter 1; there should be a space after the closing parenthesis )",
    ),
    (
        '"@{(1 / 2) a|b}"',
        "invalid @{} at letter 1; '1 / 2' is equal to 0.5 which is not a whole integer number",
    ),
    (
        '"@{(1 - 1) a|b}"',
        "invalid @{} at letter 1; '1 - 1' is equal to 0 which is not a positive number",
    ),
]

ROLL = Unknown("roll", "is random (line 80)")
DEVICE = "depends on the device or the store"
TIME_ZONE = "depends on the device's time zone"


def scope(**temps: object) -> Scope:
    return Scope(TEMPS | temps, dict(STATS), SCENE, LINE)


def same(a: object, b: object) -> bool:
    """The same JavaScript value: an int for a whole number, and NaN equal to NaN."""
    return type(a) is type(b) and (a == b or text(a) == text(b))


@pytest.mark.parametrize(("expr", "value"), VALUES)
def test_expression_values(expr, value):
    assert same(evaluate(expr, scope()), value)


@pytest.mark.parametrize(("expr", "message"), ERRORS)
def test_expression_errors(expr, message):
    with pytest.raises(ExpressionError) as error:
        evaluate(expr, scope())
    assert str(error.value) == message


def test_expression_leaves_the_values_unchanged():
    run = scope()
    temps, stats = dict(run.temps), dict(run.stats)
    evaluate('("${name}" & (time_remain - 1)) & word[count - 1]', run)
    assert (run.temps, run.stats) == (temps, stats)


def test_expression_tokens():
    assert tokenize('not (x) and y[2]%+"s"') == [
        Token("FUNCTION", "not (", 5, "not"),
        Token("VAR", "x", 6),
        Token("CLOSE_PARENTHESIS", ")", 7),
        Token("NAMED_OPERATOR", "and", 11),
        Token("VAR", "y", 13),
        Token("OPEN_SQUARE", "[", 14),
        Token("NUMBER", "2", 15),
        Token("CLOSE_SQUARE", "]", 16),
        Token("FAIRMATH", "%+", 18),
        Token("STRING", '"s"', 21),
    ]


@pytest.mark.parametrize(
    ("expr", "names"),
    [
        ("not (Brave) and y[2] modulo True", ["brave", "y"]),
        ('name & "an unclosed string with x', ["name"]),
        ("a ; b", ["a", "b"]),  # no token starts with ;
        ("\u201cx\u201d = y", ["x", "y"]),  # tokenize stops at a curly quote
        ("round\u00a0(x)", ["x"]),  # JavaScript white space before the parenthesis
    ],
)
def test_variable_names_reads_on_where_tokenize_stops(expr, names):
    assert variable_names(expr) == names


def test_expression_needs_a_title_for_choice_title():
    with pytest.raises(ExpressionError, match=r"^This game is missing a \*title command$"):
        evaluate("choice_title", Scope({}, {}))


@pytest.mark.parametrize(
    ("expr", "unknown"),
    [
        ("choice_is_steam", Unknown("choice_is_steam", DEVICE)),
        ("choice_time_stamp", Unknown("choice_time_stamp", "depends on the clock")),
        ("choice_is_steam and true", Unknown("choice_is_steam", DEVICE)),
        ('timestamp("July 1, 2013")', Unknown('timestamp("July 1, 2013")', TIME_ZONE)),
        ('timestamp("2013-07-01T10:00")', Unknown('timestamp("2013-07-01T10:00")', TIME_ZONE)),
        ("roll + 1", ROLL),
        ("(roll > 3) or true", ROLL),
        ("true and roll", ROLL),
        ('roll and "abc"', ROLL),
        ("not(roll)", ROLL),
        ("word[roll]", ROLL),
        ("{roll}", ROLL),
        ('"You rolled ${roll}."', ROLL),
        ('"@{roll a|b}"', ROLL),
        ("50 < auto(70, bal)", ROLL),
    ],
)
def test_expression_unknown_values(expr, unknown):
    run = scope(roll=ROLL)
    run.stats["auto_chap_1_bal"] = ROLL
    assert evaluate(expr, run) == unknown


@pytest.mark.parametrize(
    ("expr", "value"), [("false and (roll > 3)", False), ("true or roll", True)]
)
def test_expression_known_despite_unknown(expr, value):
    """`and` and `or` do not need their right side when the left one decides."""
    assert evaluate(expr, scope(roll=ROLL)) is value


@pytest.mark.parametrize(
    ("expr", "message"),
    [
        ("roll + missing", "Non-existent variable 'missing'"),
        ("roll 1", "Invalid expression at char 6, expected OPERATOR, was: NUMBER [1]"),
        ('"${roll} ${name"', "invalid ${} variable substitution at letter 9"),
        ('roll + "abc"', "Not a number: abc"),
        ("roll / 0", "can't divide by zero"),
        ("150 %+ roll", "Can't fairAdd to non-percentile value: 150"),
        (
            "roll # 0",
            "There is no character at position 0; the position must be greater than or equal to 1.",
        ),
        ('false and (roll + "abc")', "Not a number: abc"),
    ],
)
def test_expression_errors_despite_unknown(expr, message):
    """The game reads every name, checks the whole expression and checks each known
    value as the operator uses it, whatever the unknown value is."""
    with pytest.raises(ExpressionError) as error:
        evaluate(expr, scope(roll=ROLL))
    assert str(error.value) == message


@pytest.mark.parametrize(
    ("a", "b", "result"),
    [("4", 4, True), (4, "4.0", True), ("true", True, True), (False, "", True), ("a", "A", False)],
)
def test_expression_equals(a, b, result):
    assert equals(a, b) is result
