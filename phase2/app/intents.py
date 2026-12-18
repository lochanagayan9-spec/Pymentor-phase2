"""
Part 1 - Intent recognition (Module 1: agent perception). Pure Python, offline.
Two cooperating methods:
  1. Regular expressions / keywords for strong signals (code snippets, error names)
  2. TF-IDF + cosine similarity against example phrasings of every intent
     (this is what lets the bot handle the SAME question in DIFFERENT words).
Below THRESHOLD the bot answers 'out_of_domain' instead of guessing.
"""
import math
import re
from collections import Counter

THRESHOLD = 0.22

INTENTS = {
    "dict_key": [
        "can a list be used as a dictionary key", "can i use a set as a dict key",
        "is it allowed to use a tuple as a key in a dictionary", "why cant i use a list as a dict key",
        "can this be a key of a dictionary", "use as dict key"],
    "set_member": [
        "can a list be stored inside a set", "can i add a dict to a set",
        "can a tuple be an element of a set", "can this be a set member"],
    "hashable": [
        "is a list hashable", "is a tuple hashable", "is a string hashable",
        "what is hashable", "is this type hashable"],
    "mutable": [
        "is a list mutable", "is a tuple immutable", "is a string mutable",
        "is a dict mutable", "can a set be changed after creation", "is it immutable"],
    "complexity": [
        "what is the time complexity of appending to a list", "how fast is list append",
        "how fast is looking up a key in a dict", "big o of inserting at the front of a list",
        "how expensive is the in operator on a list", "cost of membership test in a set",
        "time complexity of dict lookup", "is deque faster than list for popleft"],
    "exception_catch": [
        "can except LookupError catch KeyError", "does except Exception catch a ValueError",
        "which exception handler catches IndexError", "is KeyError a subclass of LookupError"],
    "error_cause": [
        "why do i get a KeyError", "what causes a TypeError", "what does IndexError mean",
        "why am i getting an error", "my code raises an exception what does it mean",
        "what causes ZeroDivisionError", "fix attribute error"],
    "identity": [
        "should i use is or == to compare with None", "difference between is and equals",
        "when to use is instead of ==", "compare a number with is"],
    "mutable_default": [
        "why does my function keep old values between calls",
        "default argument list shared between calls", "mutable default argument bug",
        "def f(x, items=[]) behaves strangely"],
    "generator": [
        "is this function a generator", "what does yield do", "is a function with yield lazy",
        "difference between generator and list"],
    "context_manager": [
        "is this class a context manager", "what is needed for the with statement",
        "does my class need enter and exit", "what is a context manager"],
    "closure": [
        "why do all my lambdas return the same value", "closure inside a loop gives wrong value",
        "late binding closures in a for loop"],
    "modify_iter": [
        "why does my loop skip elements when i remove items", "removing from a list while iterating",
        "modifying a collection during iteration"],
    "library": [
        "what does the collections module do", "explain the copy module", "tell me about dataclasses",
        "what is functools", "explain this python library"],
    "greeting": ["hi", "hello", "hey", "help", "what can you do", "good morning"],
}

STOP = set("a an the is are of to in on for and or it be can i my me do does how what why when this that with as at by from "
           "you your please tell explain".split())


def tokenize(text: str):
    return [w for w in re.findall(r"[a-z_]+", text.lower()) if w not in STOP or w in ("in",)]


class _Tfidf:
    def __init__(self):
        self.docs = [(intent, tokenize(ex)) for intent, exs in INTENTS.items() for ex in exs]
        df = Counter(w for _, toks in self.docs for w in set(toks))
        n = len(self.docs)
        self.idf = {w: math.log((1 + n) / (1 + c)) + 1 for w, c in df.items()}
        self.vecs = [(i, self._vec(t)) for i, t in self.docs]

    def _vec(self, toks):
        tf = Counter(toks)
        v = {w: c * self.idf.get(w, 0.0) for w, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {w: x / norm for w, x in v.items()}

    def classify(self, text):
        q = self._vec(tokenize(text))
        scores = {}
        for intent, v in self.vecs:                      # best matching example per intent
            s = sum(q.get(w, 0.0) * x for w, x in v.items())
            scores[intent] = max(scores.get(intent, 0.0), s)
        best = max(scores, key=scores.get)
        return best, scores[best]


_MODEL = _Tfidf()

# ------------------------------------------------------------------ entities
TYPE_WORDS = {
    "list": "list", "lists": "list", "array": "list", "dictionary": "dict", "dict": "dict", "dicts": "dict",
    "set": "set", "sets": "set", "tuple": "tuple", "tuples": "tuple", "frozenset": "frozenset",
    "string": "str", "strings": "str", "str": "str", "int": "int", "integer": "int", "ints": "int",
    "float": "float", "bool": "bool", "boolean": "bool", "bytes": "bytes", "deque": "deque",
    "bytearray": "bytearray", "complex": "complex",
}


def find_types(text: str):
    out = []
    for w in re.findall(r"[a-z]+", text.lower()):
        t = TYPE_WORDS.get(w)
        if t and t not in out:
            out.append(t)
    return out


def find_errors(text: str):
    names = re.findall(r"\b([A-Za-z]*Error|Exception)\b", text)
    canon = []
    for n in names:
        n = n[0].upper() + n[1:] if n.lower() != "exception" else "Exception"
        low = {"keyerror": "KeyError", "indexerror": "IndexError", "typeerror": "TypeError",
               "valueerror": "ValueError", "attributeerror": "AttributeError", "nameerror": "NameError",
               "lookuperror": "LookupError", "zerodivisionerror": "ZeroDivisionError",
               "filenotfounderror": "FileNotFoundError", "oserror": "OSError",
               "arithmeticerror": "ArithmeticError"}.get(n.lower(), n)
        if low not in canon:
            canon.append(low)
    return canon


def has_code(text: str):
    return {
        "default": re.search(r"def\s+(\w+)\s*\([^)]*?(\w+)\s*=\s*(\[\]|\{\}|set\(\)|list\(\)|dict\(\))", text),
        "yield": re.search(r"\byield\b", text),
        "def": re.search(r"def\s+(\w+)\s*\(", text),
        "cm_class": re.search(r"class\s+(\w+)", text),
        "enter": "__enter__" in text, "exit": "__exit__" in text,
        "lambda_loop": re.search(r"for\b.*\blambda\b", text, re.S),
        "mod_iter": re.search(r"for\s+\w+\s+in\s+(\w+)\s*:.*\1\.(remove|pop|append|insert)", text, re.S),
    }


def recognise_intent(text: str):
    """Return (intent, confidence). Regex signals win; otherwise TF-IDF cosine."""
    t = text.strip()
    code = has_code(t)
    if code["default"]:
        return "mutable_default", 1.0
    if code["lambda_loop"]:
        return "closure", 1.0
    if code["mod_iter"]:
        return "modify_iter", 1.0
    if code["enter"] or code["exit"]:
        return "context_manager", 1.0
    if code["yield"] and code["def"]:
        return "generator", 1.0
    if re.search(r"\bwhy\??$|^\s*(why|how come|explain that|justify)\b[\s\?]*$", t.lower()):
        return "why", 1.0
    if re.search(r"\b(library|module|package)\b", t.lower()) or re.search(r"\w+_v\d+|\w+_\w+", t):
        if not re.search(r"(?i)context manager", t):
            return "library", 0.9
    if re.search(r"(?i)\bis\b.*\bor\b\s*==|==\s*or\s*is\b|\bis\b.*\bNone\b|== *None", t):
        return "identity", 1.0
    intent, score = _MODEL.classify(t)
    # domain gate: need either a strong cosine or a domain keyword
    domain_kw = bool(find_types(t) or find_errors(t) or re.search(
        r"(?i)python|generator|yield|lambda|closure|iterat|hash|mutable|dict|key|complex|append|big.?o|context", t))
    if score < THRESHOLD or (score < 0.35 and not domain_kw):
        return "out_of_domain", score
    return intent, score
