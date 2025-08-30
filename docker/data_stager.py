import pandas as pd
import os
import pyarrow as pa
import pyarrow.parquet as pq

# Input/output paths
INPUT_CSV_PATH = '/app/data/raw/marketing_campaign_dataset.csv' # Ensure this matches your downloaded file name
OUTPUT_PARQUET_DIR = '/app/data/staged/'
OUTPUT_PARQUET_FILE = os.path.join(OUTPUT_PARQUET_DIR, 'staged_ad_performance.parquet')

def stage_data():
    print(f"Starting data staging process. Looking for raw data at: {INPUT_CSV_PATH}")
    os.makedirs(OUTPUT_PARQUET_DIR, exist_ok=True)

    if not os.path.exists(INPUT_CSV_PATH):
        print(f"Input CSV file not found at {INPUT_CSV_PATH}")
        exit(1)

    try:
        # Step 1: Load CSV
        df = pd.read_csv(INPUT_CSV_PATH)
        print("Raw data loaded successfully. Shape:", df.shape)

        # Step 2: Standardize column names (SQL/BigQuery safe)
        df.columns = (
            df.columns.str.lower()
                     .str.replace(' ', '_')
                     .str.replace('[^a-z0-9_]', '', regex=True)
        )

        # Step 3: Parse date column
        if 'date' in df.columns:
            # Coerce errors means invalid dates become NaT (Not a Time)
            df['date'] = pd.to_datetime(df['date'], errors='coerce')
            # Drop rows where date conversion failed (if you want to strictly remove bad dates)
            df = df.dropna(subset=['date'])
            # CRITICAL FIX: Explicitly floor to milliseconds for Spark compatibility
            df['date'] = df['date'].dt.floor('ms')
            print("Converted 'date' column to datetime format and floored to milliseconds.")
        else:
            print("No 'date' column found in dataset.")

        # Step 4: Handle nulls in numeric columns
        numeric_cols = ['impressions', 'clicks', 'conversions', 'ad_spend', 'duration_days', 'roi', 'engagement_score']
        for col in numeric_cols:
            if col in df.columns:
                nulls_before = df[col].isnull().sum()
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0).astype(float)
                if nulls_before > 0:
                    print(f"Imputed {nulls_before} nulls in {col} with 0 and ensured float type.")
            else:
                print(f"Warning: Column '{col}' not found in dataset: {col}")

        # Ensure 'acquisition_cost' is also handled as numeric if it was an object type
        if 'acquisition_cost' in df.columns and df['acquisition_cost'].dtype == 'object':
             nulls_before = df['acquisition_cost'].isnull().sum()
             df['acquisition_cost'] = df['acquisition_cost'].astype(str).str.replace(r'[$,]', '', regex=True)
             df['acquisition_cost'] = pd.to_numeric(df['acquisition_cost'], errors='coerce').fillna(0).astype(float)
             if nulls_before > 0:
                 print(f"Cleaned and imputed {nulls_before} nulls in 'acquisition_cost' with 0.")


        print(f"Cleaned data shape: {df.shape}")
        print(df.info()) # Print info AFTER all cleaning for accurate dtypes
        print(f"PyArrow version: {pa.__version__}") # Print PyArrow version for debugging

        # Step 5: Export to Parquet (without 'coerce_timestamps' or 'timestamp_unit')
        # Pandas datetime64[ns] floored to milliseconds should be handled correctly by PyArrow
        table = pa.Table.from_pandas(df, preserve_index=False)
        pq.write_table(table, OUTPUT_PARQUET_FILE)
        print(f"✅ Data staged successfully at: {OUTPUT_PARQUET_FILE}")

    except Exception as e:
        print(f"❌ An error occurred during staging: {e}")
        exit(1)

if __name__ == "__main__":
    stage_data()