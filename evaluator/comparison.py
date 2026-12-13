
import math


UNORDERED_FUNCTIONS = {
    "similar_elements",
    "find_char_long",
    "extract_singly",
    "common_in_nested_lists",
}


def results_match(name, actual, expected, atol=0.0):
    if name in UNORDERED_FUNCTIONS:
        return set(actual) == set(expected)

    if actual == expected:
        return True

    if (
        isinstance(expected, float)
        and type(actual) is float
        and math.isfinite(expected)
    ):
        return abs(actual - expected) <= (atol or 1e-6) + 1e-7 * abs(expected)

    return False
