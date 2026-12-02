from typing import List, Tuple, Optional, Dict, Any
from collections import OrderedDict
import numpy as np
import scipy.sparse as sp
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

class LogFeatureExtractor:
    """
    Extracts sparse float32 TF-IDF feature representations supporting:
    1. Word n-grams (standard lexical tokens)
    2. Character n-grams (sub-word fragments, robust against obfuscation)
    3. Template-based TF-IDF (focusing purely on structural syntax)

    Includes bounded in-memory feature artifact caching to eliminate redundant vectorization
    without unbounded heap retention.
    """
    _cache: "OrderedDict[str, Tuple[sp.csr_matrix, List[str]]]" = OrderedDict()
    _MAX_CACHE_ENTRIES: int = 2

    def __init__(
        self,
        feature_type: str = "word_tfidf",  # word_tfidf, char_tfidf, template_tfidf
        max_features: int = 1000,
        ngram_range: Optional[Tuple[int, int]] = None,
        sublinear_tf: bool = True
    ):
        self.feature_type = feature_type.lower()
        self.max_features = max_features
        self.sublinear_tf = sublinear_tf

        if self.feature_type == "char_tfidf":
            self.ngram_range = ngram_range or (3, 5)
            self.vectorizer = TfidfVectorizer(
                max_features=self.max_features,
                analyzer="char_wb",
                ngram_range=self.ngram_range,
                sublinear_tf=self.sublinear_tf,
                dtype=np.float32,
            )
        else:
            self.ngram_range = ngram_range or (1, 2)
            self.vectorizer = TfidfVectorizer(
                max_features=self.max_features,
                analyzer="word",
                ngram_range=self.ngram_range,
                sublinear_tf=self.sublinear_tf,
                token_pattern=r'(?u)\b[a-zA-Z0-9_\-\*<>]+\b',
                stop_words='english',
                dtype=np.float32,
            )

        self.is_fitted = False

    def fit_transform(self, texts: List[str], cache_key: Optional[str] = None) -> sp.csr_matrix:
        if not texts:
            raise ValueError("Cannot extract features from empty text collection")

        if cache_key:
            full_key = f"{cache_key}_{self.feature_type}_{self.max_features}"
            if full_key in self._cache:
                X_cached, features_cached = self._cache[full_key]
                self._cache.move_to_end(full_key)
                self.is_fitted = True
                self._feature_names = features_cached
                return X_cached

        X = self.vectorizer.fit_transform(texts)
        self.is_fitted = True
        X_norm = normalize(X, norm='l2', copy=False)
        self._feature_names = list(self.vectorizer.get_feature_names_out())

        if cache_key:
            full_key = f"{cache_key}_{self.feature_type}_{self.max_features}"
            while len(self._cache) >= self._MAX_CACHE_ENTRIES:
                self._cache.popitem(last=False)
            self._cache[full_key] = (X_norm, self._feature_names)

        return X_norm

    def transform(self, texts: List[str]) -> sp.csr_matrix:
        if not self.is_fitted:
            raise RuntimeError("Vectorizer must be fitted before transforming new data")
        X = self.vectorizer.transform(texts)
        return normalize(X, norm='l2', copy=False)

    def get_feature_names(self) -> List[str]:
        if not self.is_fitted:
            return []
        if hasattr(self, "_feature_names"):
            return self._feature_names
        return list(self.vectorizer.get_feature_names_out())

    @classmethod
    def clear_cache(cls):
        cls._cache.clear()
