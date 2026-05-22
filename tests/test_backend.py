import unittest
import os
import sys

# Ensure app directory is in Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.auth import hash_password, verify_password
from app.search import levenshtein_distance, Trie, UserSearchIndex, tokenize

class TestAuthentication(unittest.TestCase):
    def test_password_hashing(self):
        password = "SecurePassword123!"
        pwd_hash, salt = hash_password(password)
        
        # Verify hash and salt generated
        self.assertIsNotNone(pwd_hash)
        self.assertIsNotNone(salt)
        self.assertNotEqual(password, pwd_hash)
        
        # Verify valid verification
        self.assertTrue(verify_password(password, pwd_hash, salt))
        # Verify incorrect password fails
        self.assertFalse(verify_password("wrong_password", pwd_hash, salt))


class TestSearchTrie(unittest.TestCase):
    def test_trie_insert_and_prefix_search(self):
        trie = Trie()
        trie.insert("john", 1)
        trie.insert("johnny", 2)
        trie.insert("joseph", 3)
        trie.insert("doe", 1)
        
        # Prefix match for 'jo' -> john (1), johnny (2), joseph (3)
        jo_matches = trie.search_prefix("jo")
        self.assertEqual(jo_matches, {1, 2, 3})
        
        # Prefix match for 'john' -> john (1), johnny (2)
        john_matches = trie.search_prefix("john")
        self.assertEqual(john_matches, {1, 2})
        
        # Prefix match for 'doe' -> (1)
        doe_matches = trie.search_prefix("doe")
        self.assertEqual(doe_matches, {1})
        
        # Prefix match for 'x' -> empty set
        self.assertEqual(trie.search_prefix("x"), set())

    def test_trie_deletion(self):
        trie = Trie()
        trie.insert("alice", 1)
        trie.insert("alex", 2)
        
        # Verify both present
        self.assertEqual(trie.search_prefix("al"), {1, 2})
        
        # Remove alice (1)
        trie.remove_word_reference("alice", 1)
        
        # Verify alice is gone, but alex (2) remains
        self.assertEqual(trie.search_prefix("alice"), set())
        self.assertEqual(trie.search_prefix("al"), {2})


class TestFuzzySearch(unittest.TestCase):
    def test_levenshtein_distance(self):
        self.assertEqual(levenshtein_distance("kitten", "sitting"), 3)
        self.assertEqual(levenshtein_distance("jhon", "john"), 2)
        self.assertEqual(levenshtein_distance("acme", "acme"), 0)
        self.assertEqual(levenshtein_distance("a", "b"), 1)
        self.assertEqual(levenshtein_distance("", "abc"), 3)

    def test_tokenization(self):
        text = "Jane Doe, +1-555-1234, work_tag!"
        tokens = tokenize(text)
        # Verify tokens contain lowercased terms and ignore characters
        self.assertIn("jane", tokens)
        self.assertIn("doe", tokens)
        self.assertIn("+1", tokens)
        self.assertIn("555", tokens)
        self.assertIn("1234", tokens)
        self.assertIn("work", tokens)


class TestUserSearchIndex(unittest.TestCase):
    def setUp(self):
        self.index = UserSearchIndex()
        self.contact1 = {
            "id": 1,
            "name": "Bruce Wayne",
            "phone": "+1-555-0199",
            "email": "bruce@waynecorp.com",
            "company": "Wayne Enterprises",
            "address": "Wayne Manor, Gotham City",
            "tags": "Family, Work",
            "is_favorite": True
        }
        self.contact2 = {
            "id": 2,
            "name": "Clark Kent",
            "phone": "+1-555-0188",
            "email": "clark@dailyplanet.com",
            "company": "Daily Planet",
            "address": "Metropolis",
            "tags": "Friends",
            "is_favorite": False
        }
        self.index.index_contact(self.contact1)
        self.index.index_contact(self.contact2)

    def test_exact_search(self):
        # Search for Bruce -> returns contact 1
        results = self.index.search("Bruce")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][0], 1)

    def test_field_scoring_priority(self):
        # Index a contact that matches 'wayne' in company name but not contact name
        # contact 1 matches 'wayne' in name AND company -> should score higher than company only
        results = self.index.search("wayne")
        self.assertTrue(len(results) >= 1)
        self.assertEqual(results[0][0], 1) # Bruce Wayne should be first

    def test_fuzzy_search(self):
        # Search for 'Clarc' instead of 'Clark' (fuzzy match, distance 1)
        results = self.index.search("Clarc")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][0], 2) # Should match Clark Kent

    def test_autocomplete_suggestions(self):
        suggestions = self.index.get_suggestions("da") # 'daily'
        self.assertIn("daily", suggestions)
        
        suggestions_empty = self.index.get_suggestions("xyz")
        self.assertEqual(suggestions_empty, [])

    def test_unindexing(self):
        # Remove Bruce
        self.index.unindex_contact(1)
        results = self.index.search("Bruce")
        self.assertEqual(results, [])

if __name__ == "__main__":
    unittest.main()
