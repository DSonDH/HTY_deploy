import os
import numpy as np
import pandas as pd
import joblib

from typing import Union
from omegaconf import OmegaConf
from utils import (
    logger,
    apply_dataTransformer,
    apply_fn_each_feature_inverse,
)


def pipeline_SHAP() -> any:
    """
    calculate SHAP value
    """
    print()
