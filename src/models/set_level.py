"""
Modèle set-level : P(joueur A gagne un set) conditionnelle aux features.
On peut entraîner un modèle pour le 1er set (p_set1) et un pour les sets suivants (p_set_after).
"""
from pathlib import Path
from typing import Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from src.features.builder import get_feature_names


class SetLevelModel:
    """
    Prédit P(joueur A gagne le set). Deux sous-modèles optionnels :
    - set1 : pour le 1er set
    - set_after : pour les sets 2+
    Si un seul modèle est fourni, il est utilisé pour tous les sets (MVP).
    """

    def __init__(
        self,
        set1_model=None,
        set_after_model=None,
        scaler=None,
        feature_names: Optional[list[str]] = None,
    ):
        self.feature_names = feature_names or get_feature_names()
        self.scaler = scaler or StandardScaler()
        self.set1_model = set1_model or LogisticRegression(max_iter=500, C=0.5)
        self.set_after_model = set_after_model  # si None, on utilise set1_model pour tout
        self._fitted = False

    def _get_X(self, features: dict | pd.DataFrame) -> np.ndarray:
        if isinstance(features, pd.DataFrame):
            X = features[self.feature_names].fillna(0).values
        else:
            X = np.array([[features.get(k, 0) for k in self.feature_names]])
        return X

    def fit(self, X: np.ndarray, y: np.ndarray, is_first_set: Optional[np.ndarray] = None):
        """
        y : 1 si joueur A gagne le set, 0 sinon.
        is_first_set : optionnel, 1 pour set 1, 0 pour set 2+. Si fourni, entraîne deux modèles.
        """
        X_scaled = self.scaler.fit_transform(X)
        if is_first_set is not None and np.any(is_first_set == 0):
            idx1 = is_first_set.ravel() == 1
            idx_after = ~idx1
            self.set1_model.fit(X_scaled[idx1], y[idx1].ravel())
            self.set_after_model = self.set_after_model or LogisticRegression(max_iter=500, C=0.5)
            self.set_after_model.fit(X_scaled[idx_after], y[idx_after].ravel())
        else:
            self.set1_model.fit(X_scaled, y.ravel())
        self._fitted = True
        return self

    def predict_proba_set1(self, features: dict | pd.DataFrame) -> float:
        """P(joueur A gagne le set 1)."""
        X = self._get_X(features)
        if not self._fitted:
            return 0.5
        X_scaled = self.scaler.transform(X)
        p = self.set1_model.predict_proba(X_scaled)[0, 1]
        return float(p)

    def predict_proba_set_after(self, features: dict | pd.DataFrame) -> float:
        """P(joueur A gagne un set après le 1er)."""
        if self.set_after_model is not None:
            X = self._get_X(features)
            X_scaled = self.scaler.transform(X)
            return float(self.set_after_model.predict_proba(X_scaled)[0, 1])
        return self.predict_proba_set1(features)

    def predict_proba_set(self, features: dict | pd.DataFrame, is_first_set: bool = True) -> float:
        if is_first_set:
            return self.predict_proba_set1(features)
        return self.predict_proba_set_after(features)

    def save(self, path: str | Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "set1_model": self.set1_model,
                "set_after_model": self.set_after_model,
                "scaler": self.scaler,
                "feature_names": self.feature_names,
                "_fitted": self._fitted,
            },
            path,
        )

    @classmethod
    def load(cls, path: str | Path) -> "SetLevelModel":
        data = joblib.load(path)
        return cls(
            set1_model=data["set1_model"],
            set_after_model=data.get("set_after_model"),
            scaler=data["scaler"],
            feature_names=data.get("feature_names"),
        )


def train_set_model(
    matches_df: pd.DataFrame,
    long_sets_df: pd.DataFrame,
    feature_cols: Optional[list[str]] = None,
    target_col: str = "won_set",
    first_set_col: Optional[str] = "is_first_set",
) -> SetLevelModel:
    """
    Entraîne le(s) modèle(s) set-level à partir d'un DataFrame de sets (long format).
    long_sets_df doit contenir une ligne par set avec les features + won_set (0/1) et optionnellement is_first_set.
    """
    feature_cols = feature_cols or get_feature_names()
    X = long_sets_df[feature_cols].fillna(0).values
    y = long_sets_df[target_col].values.reshape(-1, 1)
    is_first = long_sets_df[first_set_col].values.reshape(-1, 1) if first_set_col and first_set_col in long_sets_df.columns else None
    model = SetLevelModel()
    model.feature_names = feature_cols
    model.fit(X, y, is_first_set=is_first)
    return model
