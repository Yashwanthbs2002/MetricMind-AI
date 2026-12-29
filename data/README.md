# Data

This project uses the Brazilian E-Commerce Public Dataset by Olist:
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

Licence: CC BY-NC-SA 4.0 (https://creativecommons.org/licenses/by-nc-sa/4.0/)

The data files are not included in this repository. To get them:

1. Download the zip file from Kaggle.
2. Unzip it into `data/raw`. There should be nine CSV files.

Folders: `raw` holds the original files, which are never edited. `processed` holds
files that the application makes, such as the document index.

No Kaggle account? `python -m metricmind.ingestion.sample_data` writes small, invented files in
the same format to `data/processed/sample`. Load them with
`python -m metricmind.ingestion.load_data --folder data/processed/sample`.
