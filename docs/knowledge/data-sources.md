# Data sources

## The Olist dataset

The data is the Brazilian E-Commerce Public Dataset by Olist, published on Kaggle under the
licence CC BY-NC-SA 4.0. It contains 99,441 real, anonymised orders from an online marketplace.
Commercial use is not allowed.

## Loading

The command `python -m metricmind.ingestion.load_data` loads seven CSV files. It is safe to run
again: existing rows are updated and nothing is doubled. Each file is loaded completely or not
at all.

## Rejected rows

A row that breaks a rule is saved in `audit.rejected_rows` with its line number, every reason
and the original values. The other rows of the file still load.

## Load history

Each load writes one row to `audit.load_runs`, with the file name, start, end, status and row
counts. A load that crashed keeps the status "running" or "failed".

## Files that are not loaded

The review and geolocation files are not loaded, because no metric uses them.

## Postal codes

Postal codes are stored as text. When they are read as numbers, 23,995 of them lose their first
zero.

## Who may use the data

The project uses public data only. Do not send private company data to a free language model
service, because the provider may use it to improve its products.
