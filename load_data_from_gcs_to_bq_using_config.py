import json
import argparse
from pyspark.sql import SparkSession
from google.cloud import storage


# ------------------------------------
# Function to read config from GCS
# ------------------------------------
def read_config_from_gcs(gcs_path):
    client = storage.Client()

    bucket_name = gcs_path.split("/")[2]
    blob_path = "/".join(gcs_path.split("/")[3:])

    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_path)

    config_data = blob.download_as_text()
    return json.loads(config_data)


# ------------------------------------
# Main
# ------------------------------------
if __name__ == "__main__":

    parser = argparse.ArgumentParser()
    parser.add_argument("--config_path", required=True, help="GCS path to config file")
    args = parser.parse_args()

    # Create Spark Session
    spark = SparkSession.builder \
        .appName("Generic GCS to BigQuery Loader") \
        .getOrCreate()

    # Read config from GCS
    config = read_config_from_gcs(args.config_path)

    project_id = config["project_id"]
    dataset = config["dataset"]
    temp_bucket = config["temporary_gcs_bucket"]

    # Loop tables
    for table in config["tables"]:

        table_name = table["name"]
        input_path = table["input_path"]
        write_mode = table["mode"]

        print(f"Processing table: {table_name}")

        df = spark.read \
            .option("header", "true") \
            .option("inferSchema", "true") \
            .csv(input_path)

        df.write \
            .format("bigquery") \
            .option("table", f"{project_id}.{dataset}.{table_name}") \
            .option("temporaryGcsBucket", temp_bucket) \
            .mode(write_mode) \
            .save()

        print(f"{table_name} loaded successfully.")

    print("All tables loaded successfully.")