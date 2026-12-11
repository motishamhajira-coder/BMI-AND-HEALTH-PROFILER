import pandas as pd
import numpy as np
from pathlib import Path

# Get the ml-recommendation directory
BASE_DIR = Path(__file__).resolve().parents[1]

# Load physical activity dataset
file_path = BASE_DIR / "data" / "raw" / "PAQ_L.xpt"

paq = pd.read_sas(file_path, format="xport")

print("Physical Activity Dataset Shape:", paq.shape)

print("\nFirst 5 rows:")
print(paq.head())# Replace SAS special missing values
paq.replace(5.397605e-79, np.nan, inplace=True)

print("\nMissing values handled.")

print("\nMissing Values:")
print(paq.isnull().sum())

print("\nMissing Value Percentages:")
print((paq.isnull().mean() * 100).round(2))

print("\nDuplicate SEQN values:")
print(paq["SEQN"].duplicated().sum())