import unittest, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.engine import unify, prove, forward_chain, Rule, proof_tree
from kb.knowledge_base import FACTS, RULES
from app.chatbot import respond


class UnifyTests(unittest.TestCase):
    def test_const_var(self):
        self.assertEqual(unify(('cie', '?x', 22), ('cie', 'Ananya', 22), {}), {'?x': 'Ananya'})
    def test_clash(self):
        self.assertIsNone(unify(('cie', 'A', 22), ('cie', 'A', 23), {}))
    def test_var_var_chain(self):
        th = unify(('p', '?x', '?y'), ('p', '?y', 5), {})
        self.assertIsNotNone(th)
    def test_occurs(self):
        self.assertIsNone(unify('?x', ('f', '?x'), {}))
    def test_arity(self):
        self.assertIsNone(unify(('p', 1), ('p', 1, 2), {}))


class ChainTests(unittest.TestCase):
    F = FACTS + [('instance_of', 'point', 'tuple'), ('all_hashable_elements', 'point')]
    def test_yes_and_no(self):
        self.assertTrue(prove(('can_be_dict_key', 'point'), self.F, RULES)[0])
        self.assertTrue(prove(('can_be_dict_key', 'int'), self.F, RULES)[0])
        self.assertFalse(prove(('can_be_dict_key', 'list'), self.F, RULES)[0])
    def test_transitive(self):
        self.assertTrue(prove(('can_catch', 'Exception', 'KeyError'), self.F, RULES)[0])
        self.assertFalse(prove(('can_catch', 'KeyError', 'LookupError'), self.F, RULES)[0])
    def test_forward_matches_backward(self):
        known = forward_chain(self.F, RULES)
        self.assertIn(('can_be_dict_key', 'point'), known)
        self.assertNotIn(('can_be_dict_key', 'list'), known)
    def test_builtin_comparison(self):
        rule = Rule(head=('eligible', '?x'), body=[('cie', '?x', '?c'), ('ge', '?c', 20)])
        self.assertTrue(prove(('eligible', 'Ananya'), [('cie', 'Ananya', 22)], [rule])[0])
        self.assertFalse(prove(('eligible', 'Ravi'), [('cie', 'Ravi', 18)], [rule])[0])
    def test_rule_count(self):
        self.assertGreaterEqual(len(RULES), 15)


class BotTests(unittest.TestCase):
    def test_no_invention(self):
        self.assertEqual(respond('t1', 'Explain the foo_bar_v3 library.')['status'], 'unknown')
        self.assertEqual(respond('t2', 'Give me a recipe for biryani.')['status'], 'out_of_domain')
    def test_follow_up_and_why(self):
        self.assertEqual(respond('t3', 'Is a tuple hashable?')['status'], 'needs_info')
        self.assertIn('Yes', respond('t3', 'yes')['response'])
        self.assertIn('R2', respond('t3', 'why?')['response'])
    def test_paraphrase(self):
        a = respond('t4', 'What is the time complexity of appending to a list?')['response']
        b = respond('t5', 'How fast is list.append()?')['response']
        self.assertIn('O(1) amortized', a); self.assertIn('O(1) amortized', b)


if __name__ == '__main__':
    unittest.main()
