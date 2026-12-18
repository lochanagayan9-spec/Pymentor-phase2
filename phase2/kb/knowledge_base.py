"""
PyMentor Phase 2 knowledge base: facts + first-order if-then rules (24 rules).
Derived from data/knowledge.md (Sections 1-8). Predicates are lower-case,
variables start with '?'.  Every rule has a name and a plain-English reading
that is shown to the user when they ask "Why?".
"""
from engine.engine import Rule

# --------------------------------------------------------------------- FACTS
FACTS = []
for t in ["int", "float", "complex", "bool", "str", "bytes"]:
    FACTS += [("immutable", t), ("atomic", t)]
for t in ["tuple", "frozenset"]:
    FACTS += [("immutable", t), ("container", t)]
for t in ["list", "dict", "set", "bytearray"]:
    FACTS += [("mutable", t), ("container", t)]

# implementation facts (KB Section 2)
FACTS += [("impl", "list", "dynamic_array"), ("impl", "dict", "hash_table"),
          ("impl", "set", "hash_table"), ("impl", "deque", "block_linked_list")]

# exception hierarchy (KB Section 7)
FACTS += [("subclass", "KeyError", "LookupError"), ("subclass", "IndexError", "LookupError"),
          ("subclass", "LookupError", "Exception"), ("subclass", "ZeroDivisionError", "ArithmeticError"),
          ("subclass", "ArithmeticError", "Exception"), ("subclass", "TypeError", "Exception"),
          ("subclass", "ValueError", "Exception"), ("subclass", "AttributeError", "Exception"),
          ("subclass", "NameError", "Exception"), ("subclass", "FileNotFoundError", "OSError"),
          ("subclass", "OSError", "Exception")]
CAUSES = {  # fact: raised_when(error, cause_text)
    "KeyError": "you look up a key that is not in the dictionary (d['missing']). Use d.get(key) or check `key in d`.",
    "IndexError": "you index a sequence beyond its length (lst[10] when len(lst) is 3).",
    "TypeError": "an operation is applied to the wrong type, e.g. 'a' + 1, or an unhashable list is used as a dict key.",
    "ValueError": "the type is right but the value is not, e.g. int('abc').",
    "AttributeError": "the object has no such attribute/method, e.g. None.append(1) or a typo in a method name.",
    "NameError": "a name is used before it is defined or is out of scope (LEGB rule).",
    "ZeroDivisionError": "you divide or take modulo by zero.",
    "FileNotFoundError": "open() is given a path that does not exist.",
}
FACTS += [("raised_when", e, c) for e, c in CAUSES.items()]

# method-resolution / language facts
FACTS += [("singleton", "None"), ("singleton", "True"), ("singleton", "False"),
          ("number_or_string", "number"), ("number_or_string", "string")]

# --------------------------------------------------------------------- RULES
RULES = [
    # --- hashability (KB 2.2, 2.3, 2.4) --------------------------------------
    Rule(name="R1", head=("hashable", "?x"), body=[("immutable", "?x"), ("atomic", "?x")],
         description="an immutable atomic type (int, str, ...) is hashable"),
    Rule(name="R2", head=("hashable", "?o"),
         body=[("instance_of", "?o", "?t"), ("immutable", "?t"), ("container", "?t"),
               ("all_hashable_elements", "?o")],
         description="an immutable container (tuple, frozenset) is hashable only if ALL its elements are hashable"),
    Rule(name="R3", head=("unhashable", "?x"), body=[("mutable", "?x")],
         description="mutable built-in types (list, dict, set) are unhashable"),
    Rule(name="R4", head=("unhashable", "?o"), body=[("contains", "?o", "?y"), ("mutable", "?y")],
         description="a container that holds a mutable element is unhashable"),
    Rule(name="R5", head=("unhashable", "?o"), body=[("instance_of", "?o", "?t"), ("mutable", "?t")],
         description="an instance of a mutable type is unhashable"),
    Rule(name="R6", head=("can_be_dict_key", "?x"), body=[("hashable", "?x")],
         description="dict keys must be hashable"),
    Rule(name="R7", head=("can_be_set_member", "?x"), body=[("hashable", "?x")],
         description="set members must be hashable"),
    Rule(name="R8", head=("cannot_be_dict_key", "?x"), body=[("unhashable", "?x")],
         description="an unhashable object can never be a dict key"),
    # --- complexity (KB 2.1, 2.3) --------------------------------------------
    Rule(name="R9", head=("lookup_cost", "?x", "O(1) average"), body=[("impl", "?x", "hash_table")],
         description="hash tables give O(1) average lookup"),
    Rule(name="R10", head=("lookup_cost", "?x", "O(1)"), body=[("impl", "?x", "dynamic_array")],
         description="a dynamic array gives O(1) index lookup"),
    Rule(name="R11", head=("append_cost", "?x", "O(1) amortized"), body=[("impl", "?x", "dynamic_array")],
         description="appending to a dynamic array is O(1) amortized"),
    Rule(name="R12", head=("insert_front_cost", "?x", "O(n)"), body=[("impl", "?x", "dynamic_array")],
         description="inserting at the front shifts every element: O(n)"),
    Rule(name="R13", head=("insert_front_cost", "?x", "O(1)"), body=[("impl", "?x", "block_linked_list")],
         description="a deque supports O(1) operations at both ends"),
    Rule(name="R14", head=("membership_cost", "?x", "O(1) average"), body=[("impl", "?x", "hash_table")],
         description="`in` on a hash table is O(1) average"),
    Rule(name="R15", head=("membership_cost", "?x", "O(n)"), body=[("impl", "?x", "dynamic_array")],
         description="`in` on a list scans every element: O(n)"),
    # --- classic traps (KB Section 8) ----------------------------------------
    Rule(name="R16", head=("shared_state_bug", "?f"), body=[("default_arg", "?f", "?t"), ("mutable", "?t")],
         description="a mutable default argument is created once and shared between calls"),
    Rule(name="R17", head=("late_binding_bug", "?f"), body=[("closure_in_loop", "?f")],
         description="closures created in a loop capture the variable, not its value"),
    Rule(name="R18", head=("iteration_bug", "?c"),
         body=[("modifies_while_iterating", "?c", "?t"), ("mutable", "?t")],
         description="changing a mutable collection while iterating it skips or breaks items"),
    # --- identity vs equality (KB 1.2) ----------------------------------------
    Rule(name="R19", head=("use_is", "?v"), body=[("singleton", "?v")],
         description="singletons (None, True, False) are compared with `is`"),
    Rule(name="R20", head=("use_eq", "?k"), body=[("number_or_string", "?k")],
         description="numbers and strings are compared with ==, never `is`"),
    # --- exceptions (KB 7.1) ---------------------------------------------------
    Rule(name="R21", head=("subclass", "?a", "?c"), body=[("subclass", "?a", "?b"), ("subclass", "?b", "?c")],
         description="subclass is transitive"),
    Rule(name="R22", head=("can_catch", "?h", "?e"), body=[("subclass", "?e", "?h")],
         description="`except H` catches E when E is a subclass of H"),
    # --- generators and context managers (KB 4.2, 6.1) -------------------------
    Rule(name="R23", head=("lazy", "?f"), body=[("uses_keyword", "?f", "yield")],
         description="a function using `yield` is a generator and evaluates lazily"),
    Rule(name="R24", head=("context_manager", "?c"),
         body=[("defines", "?c", "__enter__"), ("defines", "?c", "__exit__")],
         description="a class defining __enter__ and __exit__ is a context manager"),
]

# Predicates the bot may ask the user about when no fact/rule decides them.
ASKABLE = {
    "all_hashable_elements": {
        "question": "Are all the items inside your tuple/frozenset hashable "
                    "(numbers, strings, other tuples)? Answer 'no' if it holds a list, dict or set.",
        "yes": lambda o: [("all_hashable_elements", o)],
        "no":  lambda o: [("contains", o, "list")],
    },
}

# Library descriptions (KB 2.5, 5.4, 6.2). Anything not listed here is UNKNOWN to the bot.
LIB = {
    "collections": "Specialised containers: deque (O(1) at both ends), defaultdict (default values for missing keys), Counter (counts hashable items), OrderedDict, namedtuple.",
    "copy": "copy.copy() makes a shallow copy (nested objects are shared); copy.deepcopy() copies recursively.",
    "contextlib": "Tools for the `with` statement; @contextmanager turns a generator with one `yield` into a context manager.",
    "dataclasses": "@dataclass auto-generates __init__, __repr__ and __eq__ from annotated fields.",
    "functools": "Higher-order function tools such as lru_cache and wraps (used when writing decorators).",
}
FACTS += [("desc", k, v) for k, v in LIB.items()]
