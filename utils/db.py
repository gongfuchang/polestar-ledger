import psycopg2
from psycopg2.extras import execute_values
import pandas as pd

import psycopg2
from psycopg2.extras import execute_values
import pandas as pd

# Define global variable
conn = None


def get_db_session():
    global conn
    if conn is None:
        conn = psycopg2.connect(
            host='localhost',
            port=5432,
            dbname='stock_data',
            user='postgres',
            password='welc0me123')
    return conn

