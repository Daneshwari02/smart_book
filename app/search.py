import re
import math
from typing import Dict, Set, List, Tuple, Optional

# Helper for tokenizing text
def tokenize(text: str) -> List[str]:
    if not text:
        return []
    # Convert to lowercase and find alphanumeric terms plus optional symbols like '+'
    tokens = re.findall(r'[a-zA-Z0-9+]+', text.lower())
    # Return unique tokens
    return list(set(t for t in tokens if len(t) > 0))

def levenshtein_distance(s1: str, s2: str) -> int:
    """Calculates Levenshtein distance between two strings using dynamic programming."""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    
    previous_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
        
    return previous_row[-1]


class TrieNode:
    def __init__(self):
        self.children: Dict[str, 'TrieNode'] = {}
        self.contact_ids: Set[int] = set()


class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, word: str, contact_id: int):
        node = self.root
        # Add to root to support empty queries or broad matching
        node.contact_ids.add(contact_id)
        for char in word:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]
            node.contact_ids.add(contact_id)

    def search_prefix(self, prefix: str) -> Set[int]:
        node = self.root
        for char in prefix:
            if char not in node.children:
                return set()
            node = node.children[char]
        return node.contact_ids

    def remove_word_reference(self, word: str, contact_id: int):
        """Recursively removes a contact_id reference from the Trie paths."""
        def _remove(node: TrieNode, word_idx: int) -> bool:
            if contact_id in node.contact_ids:
                node.contact_ids.remove(contact_id)
            if word_idx == len(word):
                return len(node.contact_ids) == 0
            
            char = word[word_idx]
            if char in node.children:
                should_delete = _remove(node.children[char], word_idx + 1)
                if should_delete:
                    del node.children[char]
            return len(node.contact_ids) == 0

        _remove(self.root, 0)


class UserSearchIndex:
    """In-memory index for a single user's contacts."""
    def __init__(self):
        self.trie = Trie()
        # Inverted index: maps term -> {contact_id}
        self.inverted_index: Dict[str, Set[int]] = {}
        # Map of contact_id -> contact details needed for scoring (name, email, company, phone, tags, etc.)
        self.contacts_data: Dict[int, dict] = {}
        # Vocabulary: set of all indexed terms for fuzzy matching
        self.vocabulary: Set[str] = set()
        # Map of contact_id -> tokens indexed, to make deletion simple
        self.contact_tokens: Dict[int, List[str]] = {}

    def index_contact(self, contact: dict):
        """Indexes a contact in the Trie and Inverted Index."""
        contact_id = contact["id"]
        self.unindex_contact(contact_id) # Ensure no duplicate indexing

        self.contacts_data[contact_id] = contact
        
        # Determine all tokens for fields
        name_tokens = tokenize(contact.get("name", ""))
        phone_tokens = tokenize(contact.get("phone", ""))
        email_tokens = tokenize(contact.get("email", ""))
        company_tokens = tokenize(contact.get("company", ""))
        address_tokens = tokenize(contact.get("address", ""))
        tags_tokens = tokenize(contact.get("tags", ""))
        
        # Combine all tokens for general search
        all_tokens = set(name_tokens + phone_tokens + email_tokens + company_tokens + address_tokens + tags_tokens)
        self.contact_tokens[contact_id] = list(all_tokens)

        # Index each token
        for token in all_tokens:
            # Insert into Trie
            self.trie.insert(token, contact_id)
            # Insert into Inverted Index
            if token not in self.inverted_index:
                self.inverted_index[token] = set()
            self.inverted_index[token].add(contact_id)
            # Add to vocabulary
            self.vocabulary.add(token)

    def unindex_contact(self, contact_id: int):
        """Removes a contact from the Trie and Inverted Index."""
        if contact_id not in self.contacts_data:
            return
        
        # Clean up details
        del self.contacts_data[contact_id]
        
        # Retrieve tokens this contact was associated with
        tokens = self.contact_tokens.pop(contact_id, [])
        for token in tokens:
            # Remove from Inverted Index
            if token in self.inverted_index:
                self.inverted_index[token].discard(contact_id)
                if not self.inverted_index[token]:
                    del self.inverted_index[token]
                    self.vocabulary.discard(token)
            
            # Remove from Trie
            self.trie.remove_word_reference(token, contact_id)

    def get_suggestions(self, prefix: str, limit: int = 5) -> List[str]:
        """Returns autocomplete search suggestions for a given input prefix."""
        prefix = prefix.strip().lower()
        if not prefix:
            return []
        
        # Find terms in vocabulary matching prefix
        matches = []
        for term in self.vocabulary:
            if term.startswith(prefix):
                matches.append(term)
        
        # Sort matches by length (shorter prefixes first)
        matches.sort(key=len)
        return matches[:limit]

    def search(self, query: str) -> List[Tuple[int, float]]:
        """
        Searches contacts for query.
        Returns a list of tuples: (contact_id, relevance_score)
        """
        query_terms = tokenize(query)
        if not query_terms:
            # If no query terms, we score all by favorite and name order
            return [(cid, 1.0 if c.get("is_favorite") else 0.0) for cid, c in self.contacts_data.items()]

        candidate_scores: Dict[int, float] = {}

        for term in query_terms:
            # 1. Exact Match
            exact_matches = self.inverted_index.get(term, set())
            for cid in exact_matches:
                score = self._calculate_field_match_weight(term, cid, is_exact=True)
                candidate_scores[cid] = candidate_scores.get(cid, 0.0) + score

            # 2. Prefix Match (only if not exact match or if exact match list is small)
            prefix_matches = self.trie.search_prefix(term)
            for cid in prefix_matches:
                if cid not in exact_matches: # Avoid double scoring exact as prefix
                    score = self._calculate_field_match_weight(term, cid, is_exact=False)
                    candidate_scores[cid] = candidate_scores.get(cid, 0.0) + score

            # 3. Fuzzy Match (Levenshtein Distance)
            # Only perform fuzzy matching for terms of length >= 3 to avoid noise
            if len(term) >= 3:
                fuzzy_terms = []
                for vocab_term in self.vocabulary:
                    # Skip if exact or prefix match (already handled)
                    if vocab_term == term or vocab_term.startswith(term):
                        continue
                    # Calculate Levenshtein distance
                    dist = levenshtein_distance(term, vocab_term)
                    # Allow distance of 1 for length 3-4, distance of 2 for length 5+
                    allowed_dist = 1 if len(term) <= 4 else 2
                    if dist <= allowed_dist:
                        fuzzy_terms.append((vocab_term, dist))
                
                for f_term, dist in fuzzy_terms:
                    f_matches = self.inverted_index.get(f_term, set())
                    for cid in f_matches:
                        # Fuzzy matches receive a fraction of exact match weight based on distance
                        base_score = self._calculate_field_match_weight(f_term, cid, is_exact=True)
                        discount = 0.5 if dist == 1 else 0.2
                        score = base_score * discount
                        candidate_scores[cid] = candidate_scores.get(cid, 0.0) + score

        # Add minor boost for favorite contacts
        for cid in candidate_scores:
            contact = self.contacts_data[cid]
            if contact.get("is_favorite"):
                candidate_scores[cid] += 0.5

        # Sort candidates by score descending
        sorted_results = sorted(candidate_scores.items(), key=lambda x: x[1], reverse=True)
        return sorted_results

    def _calculate_field_match_weight(self, term: str, contact_id: int, is_exact: bool) -> float:
        """Determines relevance score based on which contact fields contain the matched term."""
        contact = self.contacts_data.get(contact_id)
        if not contact:
            return 0.0

        weight = 0.0
        # Check Name (highest priority)
        if term in tokenize(contact.get("name", "")):
            weight += 10.0
        
        # Check Phone
        if term in tokenize(contact.get("phone", "")):
            weight += 8.0
            
        # Check Email
        if term in tokenize(contact.get("email", "")):
            weight += 6.0

        # Check Company
        if term in tokenize(contact.get("company", "")):
            weight += 4.0

        # Check Tags
        if term in tokenize(contact.get("tags", "")):
            weight += 3.0

        # Check Address
        if term in tokenize(contact.get("address", "")):
            weight += 1.0

        # Discount if it's only a prefix match rather than an exact term match
        if not is_exact:
            weight *= 0.5

        return weight


# Global Search Engine Manager
class SearchEngineManager:
    def __init__(self):
        # Maps user_id -> UserSearchIndex
        self.indices: Dict[int, UserSearchIndex] = {}

    def get_user_index(self, user_id: int) -> UserSearchIndex:
        if user_id not in self.indices:
            self.indices[user_id] = UserSearchIndex()
        return self.indices[user_id]

    def remove_user_index(self, user_id: int):
        if user_id in self.indices:
            del self.indices[user_id]

    def load_user_contacts(self, user_id: int, contacts: List[dict]):
        """Bulk indexes contacts for a user (typically at startup or login)."""
        idx = self.get_user_index(user_id)
        for contact in contacts:
            idx.index_contact(contact)


# Single shared instance
search_manager = SearchEngineManager()
