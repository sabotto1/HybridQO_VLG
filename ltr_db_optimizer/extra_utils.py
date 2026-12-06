import random
from ltr_db_optimizer.parser import SQLParser
from ltr_db_optimizer.enumeration_algorithm.table_info import TPCHTableInformation
from ltr_db_optimizer.enumeration_algorithm.table_info_imdb import IMDBTableInformation

from ltr_db_optimizer.enumeration_algorithm.table_info_stats import STATSTableInformation

from ltr_db_optimizer.model.metrics import ndcg
import copy
import pyodbc
import os
import pandas as pd
from datetime import datetime


def get_the_split_of_training_data_finetune(plan_keys, valid_ratio, test_ratio, workload):
    '''
    group training data by the distribution of runtime or the number of joins
    '''
    seed = 139
    random.seed(seed)

    key_df = pd.DataFrame(plan_keys, columns=['key'])

    print('key df head: ', key_df.head(5))

    key_df["Job_nr"] = list(map(lambda x: x.split("_")[0], key_df['key'].values.tolist()))  # Job443v1_be_sp0
    key_df["Subquery"] = list(map(lambda x: '_'.join(x.split("_")[:-1]), key_df['key'].values.tolist()))

    print('key_df, before drop duplicates: ', len(key_df), key_df.head(5))
    key_df = key_df.drop_duplicates(keep='first', subset=['Subquery'])
    print('the nr of subquery after drop duplicates: ', len(key_df))
    print('key_df, after drop duplicates: ', key_df.head(5))

    subquery_list = key_df['key'].values.tolist()

    subquery_joins = {}
    nr_joins_list = []

    for subquery in subquery_list:
        job_nr, subquery_nr, plan_nr = subquery.split("_")
        if "tpch" in workload:
            with open(f"Data/subplans_{workload}/{job_nr}/{subquery_nr}/{plan_nr}.txt", "r") as f:
                plan_xml = f.read()
                sql_full = plan_xml.split("OPTION")[0]

            sql_full = sql_full.replace("tcph", "tpch")
            sql_dict, alias_dict = SQLParser.from_sql(sql_full, temp_table_info=TPCHTableInformation())

        elif ("job" in workload) or ('imdb' in workload):
            with open(f"Data/subplans_{workload}/{job_nr}/{subquery_nr}/{plan_nr}.txt", "r") as f:
                plan_xml = f.read()
                sql_full = plan_xml.split("OPTION")[0]
            # print('sql full:', sql_full)
            ### parse query
            sql_dict, alias_dict = SQLParser.from_sql(sql_full, temp_table_info=IMDBTableInformation())
            # print('how many joins: ', len(sql_dict["Joins"]))
        elif "stats" in workload:
            with open(f"Data/subplans_{workload}/{job_nr}/{subquery_nr}/{plan_nr}.txt",
                      "r") as f:
                plan_xml = f.read()
                sql_full = plan_xml.split("OPTION")[0]
            # print('sql full:', sql_full)
            ### parse query
            sql_dict, alias_dict = SQLParser.from_sql(sql_full, temp_table_info=STATSTableInformation())

        sq_name = "_".join([job_nr, subquery_nr])
        subquery_joins[sq_name] = [len(sql_dict["Joins"])]

        nr_joins_list.append(len(sql_dict["Joins"]))

    job_joins_df = pd.DataFrame(subquery_joins).T
    job_joins_df.columns = ['nr_joins']
    unique_nr_joins_list = list(set(nr_joins_list))

    split_valid = []
    split_test = []
    print('unique_nr_joins_list:', unique_nr_joins_list)
    for nr_jo in unique_nr_joins_list:
        temp_df = job_joins_df[job_joins_df['nr_joins'] == nr_jo]
        print('number of joins and number of jobs having that number of joins: ', nr_jo, len(temp_df))
        valid_len = int(len(temp_df)*valid_ratio)
        test_len = int(len(temp_df)*test_ratio)
        valid_test_portion = random.sample(list(temp_df.index), valid_len + test_len)
        valid_portion = random.sample(valid_test_portion, valid_len)
        test_portion = [job for job in valid_test_portion if job not in valid_portion]

        split_valid.extend(valid_portion)
        split_test.extend(test_portion)

    random.shuffle(split_valid)
    random.shuffle(split_test)
    print('the number of subqueries for validation: ', len(split_valid))
    print('the number of subqueries for test: ', len(split_test))
    print('the number of subqueries for training: ', len([job for job in key_df["Subquery"].values.tolist() if job not in (split_valid+split_test)]))

    split_train = [job for job in key_df["Subquery"].values.tolist() if job not in (split_valid+split_test)]
    return split_valid, split_test, split_train



def get_the_split_of_training_data(plan_keys, valid_ratio, test_ratio, workload):
    '''
    group training data by the distribution of runtime or the number of joins
    '''
    seed = 139
    random.seed(seed)

    key_df = pd.DataFrame(plan_keys, columns=['key'])

    print('key df head: ', key_df.head(5))

    key_df["Job_nr"] = list(map(lambda x: x.split("_")[0], key_df['key'].values.tolist()))  # Job443v1_be_sp0
    key_df["Subquery"] = list(map(lambda x: '_'.join(x.split("_")[:-1]), key_df['key'].values.tolist()))

    print('key_df, before drop duplicates: ', len(key_df), key_df.head(5))
    key_df = key_df.drop_duplicates(keep='first', subset=['Subquery'])
    print('the nr of subquery after drop duplicates: ', len(key_df))
    print('key_df, after drop duplicates: ', key_df.head(5))

    subquery_list = key_df['key'].values.tolist()

    subquery_joins = {}
    nr_joins_list = []

    for subquery in subquery_list:
        job_nr, subquery_nr, plan_nr = subquery.split("_")
        if "tpch" in workload:
            with open(f"Data/subplans_{workload}/{job_nr}/{subquery_nr}/{plan_nr}.txt", "r") as f:
                plan_xml = f.read()
                sql_full = plan_xml.split("OPTION")[0]

            sql_full = sql_full.replace("tcph", "tpch")
            sql_dict, alias_dict = SQLParser.from_sql(sql_full, temp_table_info=TPCHTableInformation())

        elif ("job" in workload) or ('imdb' in workload):
            with open(f"Data/subplans_{workload}/{job_nr}/{subquery_nr}/{plan_nr}.txt", "r") as f:
                plan_xml = f.read()
                sql_full = plan_xml.split("OPTION")[0]
            # print('sql full:', sql_full)
            ### parse query
            sql_dict, alias_dict = SQLParser.from_sql(sql_full, temp_table_info=IMDBTableInformation())
            # print('how many joins: ', len(sql_dict["Joins"]))
        elif "stats" in workload:
            with open(f"Data/subplans_{workload}/{job_nr}/{subquery_nr}/{plan_nr}.txt",
                      "r") as f:
                plan_xml = f.read()
                sql_full = plan_xml.split("OPTION")[0]
            # print('sql full:', sql_full)
            ### parse query
            sql_dict, alias_dict = SQLParser.from_sql(sql_full, temp_table_info=STATSTableInformation())

        sq_name = "_".join([job_nr, subquery_nr])
        subquery_joins[sq_name] = [len(sql_dict["Joins"])]

        nr_joins_list.append(len(sql_dict["Joins"]))

    job_joins_df = pd.DataFrame(subquery_joins).T
    job_joins_df.columns = ['nr_joins']
    unique_nr_joins_list = list(set(nr_joins_list))

    split_valid = []
    split_test = []
    print('unique_nr_joins_list:', unique_nr_joins_list)
    for nr_jo in unique_nr_joins_list:
        temp_df = job_joins_df[job_joins_df['nr_joins'] == nr_jo]
        print('number of joins and number of jobs having that number of joins: ', nr_jo, len(temp_df))
        valid_len = int(len(temp_df)*valid_ratio)
        test_len = int(len(temp_df)*test_ratio)
        valid_test_portion = random.sample(list(temp_df.index), valid_len + test_len)
        valid_portion = random.sample(valid_test_portion, valid_len)
        test_portion = [job for job in valid_test_portion if job not in valid_portion]

        split_valid.extend(valid_portion)
        split_test.extend(test_portion)

    random.shuffle(split_valid)
    random.shuffle(split_test)
    print('the number of subqueries for validation: ', len(split_valid))
    print('the number of subqueries for test: ', len(split_test))
    print('the number of subqueries for training: ', len([job for job in key_df["Subquery"].values.tolist() if job not in (split_valid+split_test)]))

    return split_valid, split_test


def get_the_split_of_training_data_by_query(plan_keys, valid_ratio, test_ratio):
    '''
    split the training data by whole queries (all subqueries of a query end up on the same side),
    so that the validation loss measures generalization to queries never seen in training
    '''
    seed = 139
    rnd = random.Random(seed)

    subqueries = sorted(set('_'.join(key.split("_")[:-1]) for key in plan_keys))
    jobs = sorted(set(subquery.split("_")[0] for subquery in subqueries))

    nr_valid = max(1, int(round(len(jobs)*valid_ratio)))
    nr_test = int(round(len(jobs)*test_ratio))
    shuffled_jobs = rnd.sample(jobs, len(jobs))
    valid_jobs = set(shuffled_jobs[:nr_valid])
    test_jobs = set(shuffled_jobs[nr_valid:nr_valid+nr_test])

    split_valid = [subquery for subquery in subqueries if subquery.split("_")[0] in valid_jobs]
    split_test = [subquery for subquery in subqueries if subquery.split("_")[0] in test_jobs]

    print('queries for validation: ', sorted(valid_jobs))
    print('queries for test: ', sorted(test_jobs))
    print('the number of subqueries for validation: ', len(split_valid))
    print('the number of subqueries for test: ', len(split_test))
    print('the number of subqueries for training: ', len(subqueries) - len(split_valid) - len(split_test))

    return split_valid, split_test


def read_runtime_csv(runtime_csv):
    '''
    read the runtimes written by LTR_enumerate_plans_VM.py (columns Job and Time, in ms; -1 = timeout)
    and return {query: seconds}; timeouts get the largest runtime of the file
    '''
    df = pd.read_csv(runtime_csv, index_col=0)
    runtimes = {str(job): float(time)/1000 for job, time in zip(df["Job"], df["Time"])}
    max_runtime = max([t for t in runtimes.values() if t >= 0], default=0)
    return {job: (t if t >= 0 else max_runtime) for job, t in runtimes.items()}


def get_list_weights(subqueries, weight_by, workload, runtime_csv="", long_threshold_s=0.0, long_weight=5.0, balance_queries="none"):
    '''
    weight of each subquery in the loss, normalized to mean 1:
    - cost: log(1 + estimated cost of the cheapest plan of the subquery), from Data/subplans_<workload>/all_cost_labels.csv
    - runtime: real SQL Server runtime of the query the subquery belongs to, either log(1 + seconds),
      or long_weight / 1 for queries slower / faster than long_threshold_s
    '''
    import numpy as np

    if weight_by == "cost":
        df = pd.read_csv(f"Data/subplans_{workload}/all_cost_labels.csv", index_col=0)
        df = df[df["cost"] > 0]
        df["Subquery"] = list(map(lambda x: '_'.join(x.split("_")[:-1]), df["sp_name"]))
        min_costs = df.groupby("Subquery")["cost"].min()
        raw = {subquery: float(np.log1p(min_costs.get(subquery, 0.0))) for subquery in subqueries}

    elif weight_by == "runtime":
        assert runtime_csv, "--weight_by runtime needs --runtime_csv"
        runtimes = read_runtime_csv(runtime_csv)
        missing = sorted(set(subquery.split("_")[0] for subquery in subqueries) - set(runtimes.keys()))
        if missing:
            print('WARNING: no runtime for queries, they get weight 1: ', missing)
        raw = {}
        for subquery in subqueries:
            seconds = runtimes.get(subquery.split("_")[0])
            if seconds is None:
                raw[subquery] = None
            elif long_threshold_s > 0:
                raw[subquery] = long_weight if seconds >= long_threshold_s else 1.0
            else:
                raw[subquery] = float(np.log1p(seconds))
    elif weight_by == "none":
        raw = {subquery: 1.0 for subquery in subqueries}
    else:
        raise ValueError(f"unknown weight_by: {weight_by}")

    # balance_queries: queries with many tables have thousands of subqueries (29a: 5412 of 12878) and would
    # dominate the loss; 'sqrt' divides each subquery weight by sqrt(#subqueries of its query),
    # 'full' by #subqueries (every query then counts the same in total)
    if balance_queries != "none":
        from collections import Counter
        per_query = Counter(subquery.split("_")[0] for subquery in subqueries)
        for subquery, w in raw.items():
            n = per_query[subquery.split("_")[0]]
            base = 1.0 if w is None else w
            raw[subquery] = base / (np.sqrt(n) if balance_queries == "sqrt" else n)
        print('subqueries per query (largest 5): ', per_query.most_common(5))

    known = [w for w in raw.values() if w is not None and w > 0]
    mean = np.mean(known) if known else 1.0
    weights = {subquery: (w/mean if w is not None and w > 0 else 1.0) for subquery, w in raw.items()}

    values = np.array(list(weights.values()))
    print(f'list weights ({weight_by}): min {values.min():.3f}, median {np.median(values):.3f}, max {values.max():.3f}')
    return weights


def get_the_split_of_jobs_list(X_train_vecs, train_ratio, workload):
    '''
    group training data by the distribution of runtime or the number of joins
    '''
    # seed = 139
    # random.seed(seed)
    # np.random.seed(seed)
    # torch.manual_seed(seed)

    subquery_list = X_train_vecs.keys()

    print('the total number of jobs before split: ', len(subquery_list))
    subquery_joins = {}
    nr_joins_list = []
    print('workload in the training data split:', workload)
    for subquery in subquery_list:
        job_nr, subquery_nr = subquery.split("_")
        plan_nr = list(X_train_vecs[subquery].keys())[0].split("_")[2]

        if "tpch" in workload:
            with open(f"Data/subplans_{workload}/{job_nr}/{subquery_nr}/{plan_nr}.txt", "r") as f:
                plan_xml = f.read()
            sql_full = plan_xml.split("OPTION")[0]
            sql_full = sql_full.replace("tcph", "tpch")
            ### parse query
            sql_dict, alias_dict = SQLParser.from_sql(sql_full, temp_table_info=TPCHTableInformation())
            # print('how many joins: ', len(sql_dict["Joins"]))
            subquery_joins[subquery] = [len(sql_dict["Joins"])]
            nr_joins_list.append(len(sql_dict["Joins"]))

        elif "job" in workload or 'imdb' in workload:
            with open(f"Data/subplans_{workload}/{job_nr}/{subquery_nr}/{plan_nr}.txt", "r") as f:
                plan_xml = f.read()
            sql_full = plan_xml.split("OPTION")[0]
            ### parse query
            sql_dict, alias_dict = SQLParser.from_sql(sql_full, temp_table_info=IMDBTableInformation())
            # print('how many joins: ', len(sql_dict["Joins"]))
            subquery_joins[subquery] = [len(sql_dict["Joins"])]
            nr_joins_list.append(len(sql_dict["Joins"]))

        elif "stats" in workload:
            with open(f"Data/subplans_{workload}/{job_nr}/{subquery_nr}/{plan_nr}.txt", "r") as f:
                plan_xml = f.read()
            sql_full = plan_xml.split("OPTION")[0]
            ### parse query
            sql_dict, alias_dict = SQLParser.from_sql(sql_full, temp_table_info=STATSTableInformation())
            # print('how many joins: ', len(sql_dict["Joins"]))
            subquery_joins[subquery] = [len(sql_dict["Joins"])]
            nr_joins_list.append(len(sql_dict["Joins"]))

    job_joins_df = pd.DataFrame(subquery_joins).T
    job_joins_df.columns = ['nr_joins']
    validation_ratio = train_ratio
    split = []

    unique_nr_joins_list = list(set(nr_joins_list))
    print('unique nr joins list:', list(unique_nr_joins_list))


    for nr_jo in unique_nr_joins_list:
        temp_df = job_joins_df[job_joins_df['nr_joins'] == nr_jo]
        print('number of joins and number of jobs having that number of joins: ', nr_jo, len(temp_df))
        portion = random.sample(list(temp_df.index), int(len(temp_df)*validation_ratio))
        split.extend(portion)
    print('the number of jobs for split: ', len(split))

    random.shuffle(split)

    return split

def ndcg_wrap(y_pred, y_true, ats=None):
    return ndcg(y_pred, y_true, ats=ats).numpy()

def add_force_scan_to_sql(sql):
    # input_sql = sql.upper()
    print('initial sql: ', sql)
    input_sql = copy.copy(sql)
    before_from, after_from = input_sql.split('FROM')
    if "WHERE" in after_from:
        before_where, after_where = after_from.split('WHERE')
        tables = before_where.split(',')

        tables_added_hint = ','.join(list(map(lambda x: x + " WITH(FORCESCAN)", tables)))

        # print(tables_added_hint)

        sql_with_hint = before_from + " FROM" + tables_added_hint + " WHERE" + after_where
        # print('input sql', input_sql)
    else:
        if "GROUP BY" in after_from:
            before_group_by, after_group_by = after_from.split('GROUP BY')
            tables = before_group_by.split(',')
            tables_added_hint = ','.join(list(map(lambda x: x + " WITH(FORCESCAN)", tables)))
            sql_with_hint = before_from + " FROM" + tables_added_hint + " GROUP BY" + after_group_by
        elif "ORDER BY" in after_from:
            before_order_by, after_order_by = after_from.split('ORDER BY')
            tables = before_order_by.split(',')
            tables_added_hint = ','.join(list(map(lambda x: x + " WITH(FORCESCAN)", tables)))
            sql_with_hint = before_from + " FROM" + tables_added_hint + " ORDER BY" + after_order_by
        else:
            tables = after_from.split(',')
            tables_added_hint = ','.join(list(map(lambda x: x + " WITH(FORCESCAN)", tables)))
            sql_with_hint = before_from + " FROM" + tables_added_hint
        # print('input sql: ', input_sql)
        # print('sql_with_hint: ', sql_with_hint)

    # sql_with_hint = sql_with_hint + " OPTION (MAXDOP 1, USE HINT ('QUERY_OPTIMIZER_COMPATIBILITY_LEVEL_130', 'FORCE_LEGACY_CARDINALITY_ESTIMATION')) "

    sql_with_hint = sql_with_hint + " OPTION (MAXDOP 1, USE HINT ('QUERY_OPTIMIZER_COMPATIBILITY_LEVEL_140', 'FORCE_DEFAULT_CARDINALITY_ESTIMATION')) "

    print("####")
    print('sql_with_hint: ', sql_with_hint)

    return sql_with_hint

def set_DBMS(db):
    SERVER = 'localhost,1433'
    DATABASE = db
    USERNAME = 'sa'
    PASSWORD = 'LX##1992'

    conn = pyodbc.connect(driver='{ODBC Driver 18 for SQL Server}',
                          server=SERVER,
                          database=DATABASE,
                          UID=USERNAME,
                          PWD=PASSWORD, TrustServerCertificate='Yes')


    # QUERY_TIMEOUT_S: optional shorter timeout (seconds) for quick evaluations; default 6 h as in the paper setup
    conn.timeout = int(os.environ.get('QUERY_TIMEOUT_S', 21600))
    print('query timeout (s): ', conn.timeout)
    cursor = conn.cursor()
    return cursor

def enumerate_by_SQL_Server(job, sql_full, folder_name, cursor, iter):

    cursor.execute("SET SHOWPLAN_XML ON")


    sql_full = add_force_scan_to_sql(sql_full)

    start_time = datetime.now()

    rows = cursor.execute(sql_full).fetchall()

    enum_end_time = datetime.now()
    enum_delta_time = (enum_end_time - start_time).total_seconds()*1000
    enum_delta_time = round(enum_delta_time, 2)

    print('planning time:', enum_delta_time)

    # print('rows[0]', rows[0])
    # print('rows[0][0]', rows[0][0])
    path_out = f"results/enumerated_plans_DB/{folder_name}/iter{iter}/{job}/"

    os.system(f"mkdir -p {path_out}")


    # sql_full_without_addtional_string = sql_full.replace("OPTION (MAXDOP 1, USE HINT ('QUERY_OPTIMIZER_COMPATIBILITY_LEVEL_130', 'FORCE_LEGACY_CARDINALITY_ESTIMATION'))", "")

    sql_full_without_addtional_string = sql_full.replace("OPTION (MAXDOP 1, USE HINT ('QUERY_OPTIMIZER_COMPATIBILITY_LEVEL_140', 'FORCE_DEFAULT_CARDINALITY_ESTIMATION'))", "")


    plan_sql = sql_full_without_addtional_string + " OPTION (RECOMPILE, USE PLAN N'" + rows[0][0] + "')"

    with open(path_out + str(0) + ".txt", "w") as f:
        f.write(plan_sql)

    cursor.execute("SET SHOWPLAN_XML OFF")
    return enum_delta_time


def preprocess_job_queries(sql_full):
    print('original sql: ', sql_full)

    if sql_full.strip().endswith(";"):
        sql_full = sql_full.strip()
        sql_full = sql_full[:-1]

    print('sql to enum: ', sql_full)

    # with open(f"{query_path}/{job}.sql", "w+") as f:
    #     f.write(sql_full)

