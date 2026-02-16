import json
from airflow import DAG
from airflow.utils.dates import days_ago
from airflow.providers.google.cloud.hooks.gcs import GCSHook
from airflow.providers.google.cloud.operators.dataproc import DataprocSubmitJobOperator
from airflow.providers.google.cloud.operators.bigquery import BigQueryInsertJobOperator
from airflow.operators.python import PythonOperator

CONFIG_BUCKET = "rameshsamplebucket"
CONFIG_OBJECT = "config/config.json"

default_args = {
    "owner": "airflow",
    "start_date": days_ago(1),
}

def read_config(**context):
    gcs_hook = GCSHook()
    config_data = gcs_hook.download(CONFIG_BUCKET, CONFIG_OBJECT)
    config = json.loads(config_data)
    context["ti"].xcom_push(key="config", value=config)

with DAG(
    dag_id="dataproc_dynamic_config_job",
    default_args=default_args,
    schedule_interval=None,
    catchup=False,
) as dag:

    get_config = PythonOperator(
        task_id="read_config",
        python_callable=read_config,
    )

    raw_layer_load = DataprocSubmitJobOperator(
        task_id="submit_pyspark_job",
        job={
            "reference": {"project_id": "{{ ti.xcom_pull(key='config')['project_id'] }}"},
            "placement": {"cluster_name": "{{ ti.xcom_pull(key='config')['cluster_name'] }}"},
            "pyspark_job": {
                "main_python_file_uri": "{{ ti.xcom_pull(key='config')['pyspark_uri'] }}",
                "args": [
                    "--config_path",
                    f"gs://{CONFIG_BUCKET}/{CONFIG_OBJECT}"
                ],
            },
        },
        region="{{ ti.xcom_pull(key='config')['region'] }}",
        project_id="{{ ti.xcom_pull(key='config')['project_id'] }}",
    )

    curated_layer_load = BigQueryInsertJobOperator(
        task_id="curated_layer_load",
        configuration={
            "query": {
                "query": "CALL `ranjanrishi-project.testdataset.sp_curated_layer_data_load`()",
                "useLegacySql": False,
            }
        },
        location="us-central1",
    )

    reporting_layer_load = BigQueryInsertJobOperator(
        task_id="reporting_layer_load",
        configuration={
            "query": {
                "query": "CALL `ranjanrishi-project.reporting.sp_kpi_report_load`()",
                "useLegacySql": False,
            }
        },
        location="us-central1",
    )

    get_config >> raw_layer_load >> curated_layer_load >> reporting_layer_load