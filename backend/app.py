from flask import Flask, request, jsonify, render_template, redirect, url_for
import pyodbc
from datetime import datetime

app = Flask(__name__)

# --- Database Configuration ---
DB_SERVER = 'Horizon_14\\SQLEXPRESS01'
DB_DATABASE = 'proj'
DB_SCHEMA = 'dbo'
TABLE1 = 'Tracker$'
TABLE2 = 'Dashboard_Design_Wise$'

# Fully qualified name to prevent errors
TABLE1_NAME = f'[{DB_DATABASE}].[{DB_SCHEMA}].[{TABLE1}]'
TABLE2_NAME = f'[{DB_DATABASE}].[{DB_SCHEMA}].[{TABLE2}]'

# --- FINAL Column Name Mapping ---
COLUMN_MAP = {
    # --- Outward / General Columns ---
    'Row Labels': 'Sum of Balance Pcs',
    'Sl# No': 'F1',
    'Date': 'F2',
    'Processor Name': 'F3',
    'Item Details': 'F4',
    'Outward PCs': '29093Twl',
    'Outward Weight': '5931#42Kg',
    'Outward DC #': 'F5',

    # --- Totals and Balances ---
    'Total Inward': '24655Twl',
    'Balance Weight': 'F30',
    'Balance Pcs': 'F31',

    # --- Inward Data Columns ---
    'Inward PCs_1': '19317',
    'Inward Weight_1': '4096#89',
    'Inward PCs_2': '4682',
    'Inward Weight_2': '931#87',
    'Inward PCs_3': '1586',
    'Inward Weight_3': '302#63',
    'Inward PCs_4': '16',
    'Inward Weight_4': '2#8',

     'Inward Date_1': 'inward_date_1',
    'Inward Date_2': 'inward_date_2',
    'Inward Date_3': 'inward_date_3',
    'Inward Date_4': 'inward_date_4',
    'Inward Date_5': 'inward_date_5',
    
    # Special case for slot 5 (Damage/Excess)
    'Damage_Excess_PCs_5':'29',
    'Damage Weight_5': '2#45',
}

# This map translates cryptic F-columns to the actual Processor Names
PROCESSOR_COLUMN_MAP = {
    "F2": "Geetha Jana",
    "F3": '(blank)',
    "F4": "Sivaranjani Garments",
    "F5": "Dharani Garments",
    "F6": "Ykp",
    "F7": "Vanitha",
    "F8": "Arul jothi",
    "F9": "Selvam",
    "F10": "Siva kumar",
    "F11": "Kasthuri",
    "F12": "Manivel",
    "F13": "Pavithra",
    "F14": "Jeeva Garments",
    "F15": "Manimegala",
    "F16": "Abi",
    "F17": "Arul",
    "F18": "Palaniyammal",
    "F19": "Puvana",
    "F20": "Thangarasu",
    "F21": "Priyanka",
    "F22": "Poovarsan",
    "F23": "Meena",
    "F24": "Sri sai Garments",
    "F25": "Sumathi",
    "F26": "Grand Total"
}

# --- Column Lists (using logical names from COLUMN_MAP keys) ---
DB_OUTWARD_COLUMNS = (
    'Sl# No', 'Date', 'Processor Name', 'Item Details', 'Outward DC #',
    'Outward PCs', 'Outward Weight'
)

# --- pyodbc Connection String ---
CONNECTION_STRING = (
    f"DRIVER={{ODBC Driver 17 for SQL Server}};"
    f"SERVER={DB_SERVER};"
    f"DATABASE={DB_DATABASE};"
    f"Trusted_Connection=yes;"
)

def get_db_connection():
    """Establishes and returns a database connection with autocommit enabled."""
    try:
        conn = pyodbc.connect(CONNECTION_STRING)
        conn.autocommit = True
        return conn
    except pyodbc.Error as ex:
        print(f"Database connection error: {ex}")
        return None

# =====================================================================
# --- Main Navigation and Report Routes ---
# =====================================================================

@app.route('/')
def index():
    """Renders the main menu page."""
    return render_template('index.html')

@app.route('/processor')
def processor():
    """
    Handles the processor-specific report page, now with date filtering.
    """
    conn = get_db_connection()
    processors_list = []
    records = []
    error_message = None
    
    # Get the form inputs from the URL
    selected_processor = request.args.get('processor')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    if conn:
        try:
            cursor = conn.cursor()
            
            # Always fetch the full list of processors for the dropdown menu
            proc_col = COLUMN_MAP['Processor Name']
            cursor.execute(f"SELECT DISTINCT [{proc_col}] FROM {TABLE1_NAME} WHERE [{proc_col}] IS NOT NULL ORDER BY [{proc_col}]")
            processors_list = [row[0] for row in cursor.fetchall()]

            # If a processor was selected, fetch their records
            if selected_processor:
                # Define the columns for the report
                report_columns = ['Item Details', 'Outward PCs', 'Outward Weight', 'Balance Pcs', 'Balance Weight']
                select_cols = ", ".join([f'[{COLUMN_MAP[col]}]' for col in report_columns])
                
                # --- DYNAMIC QUERY BUILDING ---
                # 1. Start with the base query and parameters
                sql = f"""SELECT {select_cols} 
                          FROM {TABLE1_NAME} 
                          WHERE [{COLUMN_MAP['Processor Name']}] = ?"""
                params = [selected_processor]

                # 2. Add date filters ONLY if both start and end dates are provided
                if start_date and end_date:
                    date_col = COLUMN_MAP['Date']
                    sql += f" AND [{date_col}] BETWEEN ? AND ?"
                    params.extend([start_date, end_date])
                
                # 3. Execute the final, dynamically built query
                cursor.execute(sql, params)
                
                # Create a list of dictionaries from the results
                rows = cursor.fetchall()
                for row in rows:
                    records.append(dict(zip(report_columns, row)))

        except Exception as e:
            error_message = f"Database error: {e}"
            print(f"❌ {error_message}")
        finally:
            conn.close()
    else:
        error_message = "Could not connect to the database."

    # Pass the selected dates back to the template to keep the fields populated
    return render_template('processor.html', 
                           processors=processors_list,
                           records=records,
                           selected_processor=selected_processor,
                           start_date=start_date,
                           end_date=end_date,
                           error=error_message)

@app.route('/design')
def design():
    """
    Handles the design-specific report page.
    This version generates the report in real-time directly from TABLE1 ('Tracker$'),
    eliminating the need for TABLE2 ('Dashboard_Design_Wise$').
    """
    conn = get_db_connection()
    designs_list = []
    display_data = {}  # This will hold our final report data: {'Processor': Balance, ...}
    error_message = None
    selected_design = request.args.get('design')

    if conn:
        try:
            cursor = conn.cursor()

            # Step 1: Get the list of all unique designs for the dropdown menu.
            # This correctly uses TABLE1 and the COLUMN_MAP.
            design_col = COLUMN_MAP['Item Details']
            cursor.execute(f"SELECT DISTINCT [{design_col}] FROM {TABLE1_NAME} WHERE [{design_col}] IS NOT NULL")
            designs_list = sorted([row[0] for row in cursor.fetchall() if row[0]])

            # Step 2: If the user has selected a design, generate the report data.
            if selected_design:
                
                # --- Get actual column names using the COLUMN_MAP ---
                processor_col = COLUMN_MAP['Processor Name']
                balance_pcs_col = COLUMN_MAP['Balance Pcs']

                # --- Build the SQL Query using the mapped column names ---
                # This query correctly calculates the total balance for each processor.
                sql = f"""
                    SELECT
                        [{processor_col}],
                        SUM(CAST([{balance_pcs_col}] AS FLOAT))
                    FROM
                        {TABLE1_NAME}
                    WHERE
                        [{design_col}] = ? AND [{processor_col}] IS NOT NULL
                    GROUP BY
                        [{processor_col}]
                    ORDER BY
                        [{processor_col}]
                """
                
                cursor.execute(sql, selected_design)
                rows = cursor.fetchall()

                # --- Process the results into the display_data dictionary ---
                for row in rows:
                    # CORRECTED: Access results by index (0 and 1) for reliability.
                    # row[0] is the processor name.
                    # row[1] is the sum of the balance pieces.
                    processor_name = row[0]
                    total_balance = row[1]
                    
                    if processor_name:
                        display_data[processor_name] = total_balance if total_balance is not None else 0

        except Exception as e:
            error_message = f"Database error: {e}"
            print(f"❌ {error_message}")
        finally:
            if conn: conn.close()
    else:
        error_message = "Could not connect to the database."

    # The template 'design.html' receives the exact same variable names,
    # so no changes are needed in your HTML file.
    return render_template('design.html', 
                           designs=designs_list, 
                           record_data=display_data, 
                           selected_design=selected_design, 
                           error=error_message) 
@app.route('/dashboard')
def dashboard():
    """Renders the dashboard page to show unique Processor and Design combinations."""
    # This function remains as you provided
    conn = get_db_connection()
    records = []
    error_message = None
    if conn:
        try:
            cursor = conn.cursor()
            sql_query = f"""
                SELECT DISTINCT [{COLUMN_MAP['Processor Name']}], [{COLUMN_MAP['Item Details']}]
                FROM {TABLE1_NAME}
                WHERE [{COLUMN_MAP['Processor Name']}] IS NOT NULL AND [{COLUMN_MAP['Item Details']}] IS NOT NULL
                ORDER BY [{COLUMN_MAP['Processor Name']}], [{COLUMN_MAP['Item Details']}]
            """
            cursor.execute(sql_query)
            rows = cursor.fetchall()
            for row in rows:
                records.append({'Processor Name': row[0], 'Item Details': row[1]})
        except Exception as e:
            error_message = f"Database error fetching dashboard data: {e}"
            print(f"❌ {error_message}")
        finally:
            conn.close()
    else:
        error_message = "Could not connect to the database."
    return render_template('dashboard.html', records=records, error=error_message)

# =====================================================================
# --- Form and API Routes ---
# =====================================================================

@app.route('/outward', methods=['GET'])
def outward_form():
    """Serves the Outward entry form and populates its dropdowns."""
    # This function remains as you provided
    sl_no_to_load = request.args.get('sl_no', type=int)
    record_data = {}
    processors_from_db = []
    designs_from_db = []
    error_message = None
    conn = get_db_connection()
    if conn:
        try:
            cursor = conn.cursor()
            proc_col = COLUMN_MAP['Processor Name']
            cursor.execute(f"SELECT DISTINCT [{proc_col}] FROM {TABLE1_NAME} WHERE [{proc_col}] IS NOT NULL ORDER BY [{proc_col}]")
            processors_from_db = [row[0] for row in cursor.fetchall()]
            item_col = COLUMN_MAP['Item Details']
            cursor.execute(f"SELECT DISTINCT [{item_col}] FROM {TABLE1_NAME} WHERE [{item_col}] IS NOT NULL ORDER BY [{item_col}]")
            designs_from_db = [row[0] for row in cursor.fetchall()]
            if sl_no_to_load:
                select_cols = ", ".join([f'[{COLUMN_MAP[col]}]' for col in DB_OUTWARD_COLUMNS])
                sql = f"SELECT {select_cols} FROM {TABLE1_NAME} WHERE [{COLUMN_MAP['Sl# No']}] = ?"
                cursor.execute(sql, sl_no_to_load)
                row = cursor.fetchone()
                if row:
                    record_data = dict(zip(DB_OUTWARD_COLUMNS, row))
                    if record_data.get('Date') and isinstance(record_data['Date'], datetime):
                        record_data['Date'] = record_data['Date'].strftime('%Y-%m-%d')
        except Exception as e:
            error_message = f"Database error: {e}"
            print(f"❌ {error_message}")
        finally:
            conn.close()
    else:
        error_message = "Could not connect to the database."
    return render_template('outward.html', record_data=record_data, processors=processors_from_db, designs=designs_from_db, error=error_message)

@app.route('/api/save-record', methods=['POST'])
def save_outward_record_api():
    """API endpoint to save data for the outward form and set/update balance."""
    data = request.get_json()
    sl_no = data.get('slNo')
    conn = None
    try:
        conn = get_db_connection()
        if not conn: raise ConnectionError("Database connection failed.")
        cursor = conn.cursor()

        total_pcs = data.get('totalPcs', 0)
        total_weight = data.get('totalWeight', 0.000)

        # This block for UPDATING an existing record is correct.
        if sl_no:
            inward_pc_cols = [f"[{COLUMN_MAP[f'Inward PCs_{x}']}]" for x in range(1, 11) if f'Inward PCs_{x}' in COLUMN_MAP]
            if 'Damage_Excess_PCs_5' in COLUMN_MAP:
                inward_pc_cols.append(f"[{COLUMN_MAP['Damage_Excess_PCs_5']}]")

            inward_weight_cols = [f"[{COLUMN_MAP[f'Inward Weight_{x}']}]" for x in range(1, 11) if f'Inward Weight_{x}' in COLUMN_MAP]
            if 'Damage Weight_5' in COLUMN_MAP:
                inward_weight_cols.append(f"[{COLUMN_MAP['Damage Weight_5']}]")
            
            sum_pcs_query = " + ".join([f"ISNULL({col}, 0)" for col in inward_pc_cols])
            sum_weight_query = " + ".join([f"ISNULL({col}, 0)" for col in inward_weight_cols])

            cursor.execute(f"SELECT ({sum_pcs_query}), ({sum_weight_query}) FROM {TABLE1_NAME} WHERE [{COLUMN_MAP['Sl# No']}] = ?", sl_no)
            inward_totals = cursor.fetchone()
            total_inward_pcs = (inward_totals[0] or 0) if inward_totals else 0
            total_inward_weight = (inward_totals[1] or 0.0) if inward_totals else 0.0

            new_balance_pcs = total_pcs - total_inward_pcs
            new_balance_weight = total_weight - total_inward_weight

            values = (
                data.get('date'), data.get('processorName'), data.get('itemDetails'),
                data.get('outwardDcNumber'), total_pcs, total_weight, 
                new_balance_pcs, new_balance_weight,
                sl_no
            )
            update_sql = f"""UPDATE {TABLE1_NAME} SET 
                                [{COLUMN_MAP['Date']}] = ?, [{COLUMN_MAP['Processor Name']}] = ?, [{COLUMN_MAP['Item Details']}] = ?, 
                                [{COLUMN_MAP['Outward DC #']}] = ?, [{COLUMN_MAP['Outward PCs']}] = ?, [{COLUMN_MAP['Outward Weight']}] = ?,
                                [{COLUMN_MAP['Balance Pcs']}] = ?, [{COLUMN_MAP['Balance Weight']}] = ? 
                            WHERE [{COLUMN_MAP['Sl# No']}] = ?"""
            cursor.execute(update_sql, values)
            message = f"Record {sl_no} updated successfully."
            new_sl_no = sl_no
            
        # --- THIS IS THE CORRECTED LOGIC FOR CREATING A NEW RECORD ---
        else: 
            # Step 1: Find the highest current Sl# No in the table.
            sl_no_col = COLUMN_MAP['Sl# No']
            cursor.execute(f"SELECT MAX(CAST([{sl_no_col}] as INT)) FROM {TABLE1_NAME}")
            max_sl_no = cursor.fetchone()[0]
            
            # Step 2: Calculate the next consecutive number.
            next_sl_no = (max_sl_no or 0) + 1 

            # Step 3: Gather all values for the new record, including the new Sl# No.
            # Balance Pcs/Weight are set to the Outward Pcs/Weight by default.
            values = (
                next_sl_no, # Use the new Sl# No we just calculated
                data.get('date'), 
                data.get('processorName'), 
                data.get('itemDetails'),
                data.get('outwardDcNumber'), 
                total_pcs, 
                total_weight,
                total_pcs,  # Balance Pcs
                total_weight # Balance Weight
            )

            # Step 4: Define the columns for the INSERT statement, including Sl# No.
            insert_cols_keys = [
                'Sl# No', 'Date', 'Processor Name', 'Item Details', 'Outward DC #', 
                'Outward PCs', 'Outward Weight', 'Balance Pcs', 'Balance Weight'
            ]
            insert_cols = ", ".join([f"[{COLUMN_MAP[col]}]" for col in insert_cols_keys])
            
            # Step 5: Create the SQL INSERT statement with the correct number of placeholders (9).
            insert_sql = f"INSERT INTO {TABLE1_NAME} ({insert_cols}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
            
            # Step 6: Execute the query.
            cursor.execute(insert_sql, values)
            
            new_sl_no = next_sl_no # The new Sl# No is the one we calculated
            message = f"New record created with Sl# No: {new_sl_no}."
        
        return jsonify({"message": message, "slNo": new_sl_no}), 200
    except Exception as e:
        print(f"❌ Error during outward save: {e}")
        return jsonify({"message": f"An internal error occurred: {e}"}), 500
    finally:
        if conn: conn.close()
@app.route('/inward')
def inward():
    """Renders the Inward entry form and populates its dropdowns."""
    # This function remains as you provided
    conn = get_db_connection()
    processors_from_db, designs_from_db = [], []
    error_message = None
    if conn:
        try:
            cursor = conn.cursor()
            proc_col = COLUMN_MAP['Processor Name']
            cursor.execute(f"SELECT DISTINCT [{proc_col}] FROM {TABLE1_NAME} WHERE [{proc_col}] IS NOT NULL ORDER BY [{proc_col}]")
            processors_from_db = [row[0] for row in cursor.fetchall()]
            item_col = COLUMN_MAP['Item Details']
            cursor.execute(f"SELECT DISTINCT [{item_col}] FROM {TABLE1_NAME} WHERE [{item_col}] IS NOT NULL ORDER BY [{item_col}]")
            designs_from_db = [row[0] for row in cursor.fetchall()]
        except Exception as e:
            error_message = f"Database error fetching dropdown data: {e}"
        finally:
            conn.close()
    else:
        error_message = "Could not connect to the database."
    return render_template('inward.html', processors=processors_from_db, designs=designs_from_db, error=error_message)

@app.route('/api/get_matching_dcs')
def get_matching_dcs():
    """API to find matching records based on processor and design."""
    processor_name = request.args.get('processorName', '').strip()
    design_name = request.args.get('designNo', '').strip()

    print("\n--- DEBUG: /api/get_matching_dcs called ---")
    print(f"Searching for Processor: '{processor_name}'")
    print(f"Searching for Design:     '{design_name}'")

    if not all([processor_name, design_name]):
        return jsonify({"error": "Processor Name and Design Name are required."}), 400

    conn = get_db_connection()
    if not conn: return jsonify({"error": "Database connection failed."}), 500

    try:
        # --- QUERY MODIFIED ---
        # Added 'Balance Pcs' and 'Balance Weight' to the SELECT statement
        sql_query = f"""SELECT
                            [{COLUMN_MAP['Outward DC #']}], 
                            [{COLUMN_MAP['Sl# No']}],
                            [{COLUMN_MAP['Outward PCs']}], 
                            [{COLUMN_MAP['Outward Weight']}],
                            [{COLUMN_MAP['Balance Pcs']}],
                            [{COLUMN_MAP['Balance Weight']}]
                        FROM {TABLE1_NAME}
                        WHERE [{COLUMN_MAP['Processor Name']}] = ? AND [{COLUMN_MAP['Item Details']}] = ?
                        AND [{COLUMN_MAP['Outward DC #']}] IS NOT NULL
                        AND [{COLUMN_MAP['Sl# No']}] IS NOT NULL"""

        cursor = conn.cursor()
        cursor.execute(sql_query, processor_name, design_name)
        rows = cursor.fetchall()

        print(f"Database query found {len(rows)} matching records.")
        print("-----------------------------------------\n")

        # --- RESULTS MODIFIED ---
        # Add the new balance fields to the dictionary being returned
        results = [
            {
                "dc_number": str(row[0]).strip(), 
                "sl_no": row[1], 
                "outward_pcs": row[2] or 0, 
                "outward_weight": row[3] or 0.0,
                "balance_pcs": row[4] or 0,      # NEW: Add balance_pcs
                "balance_weight": row[5] or 0.0  # NEW: Add balance_weight
            }
            for row in rows if row[0] is not None
        ]

        unique_results = [dict(t) for t in {tuple(d.items()) for d in results}]
        sorted_results = sorted(unique_results, key=lambda x: x['dc_number'])

        return jsonify(sorted_results)
    except Exception as e:
        print(f"Database Query Error: {e}")
        return jsonify({"error": f"A database query error occurred: {e}"}), 500
    finally:
        if conn: conn.close()
# =================================================================================
# --- THIS IS THE UPDATED FUNCTION ---
# =================================================================================
@app.route('/api/save_inward', methods=['POST'])
def save_inward():
    """
    API to save inward data, including the specific date for the entry.
    """
    data = request.json
    
    try:
        target_sl_no = int(data.get('sl_no'))
        inward_pcs = int(data.get('inwardPieces', 0))
        inward_weight = float(data.get('inwardWeight', 0.0))
        # Get the new date field from the request, using the key 'inwardDate' from the JS
        inward_date = data.get('inwardDate') 
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Invalid input data."}), 400

    if not all([target_sl_no, inward_date]):
        return jsonify({"success": False, "message": "Record ID and Inward Date are required."}), 400

    conn = get_db_connection()
    if not conn: 
        return jsonify({"success": False, "message": "Database connection failed."}), 500

    try:
        cursor = conn.cursor()
        
        # The list of slots now includes the key for the date column
        slot_keys = [
            ('Inward PCs_1', 'Inward Weight_1', 'Inward Date_1'),
            ('Inward PCs_2', 'Inward Weight_2', 'Inward Date_2'),
            ('Inward PCs_3', 'Inward Weight_3', 'Inward Date_3'),
            ('Inward PCs_4', 'Inward Weight_4', 'Inward Date_4'),
            ('Damage_Excess_PCs_5', 'Damage Weight_5', 'Inward Date_5')
        ]

        slot_found = False
        for i, (pcs_key, weight_key, date_key) in enumerate(slot_keys, 1):
            slot_pcs_col = COLUMN_MAP.get(pcs_key)
            slot_weight_col = COLUMN_MAP.get(weight_key)
            slot_date_col = COLUMN_MAP.get(date_key) # Get the matching date column

            if not all([slot_pcs_col, slot_weight_col, slot_date_col]): continue

            # Check if the current inward slot is empty
            cursor.execute(f"SELECT [{slot_pcs_col}] FROM {TABLE1_NAME} WHERE [{COLUMN_MAP['Sl# No']}] = ?", target_sl_no)
            slot_value = cursor.fetchone()

            if slot_value and (slot_value[0] is None or slot_value[0] == 0):
                slot_found = True
                
                # The UPDATE statement now includes the date column and its value
                update_statement = f"""
                    UPDATE {TABLE1_NAME} 
                    SET [{slot_pcs_col}] = ?, [{slot_weight_col}] = ?, [{slot_date_col}] = ?
                    WHERE [{COLUMN_MAP['Sl# No']}] = ?"""
                
                # Execute with the inward_date value
                cursor.execute(update_statement, inward_pcs, inward_weight, inward_date, target_sl_no)
                
                # Recalculate balances after saving
                all_inward_pcs_keys = [key for key, _, _ in slot_keys]
                sum_pcs_query = " + ".join([f"ISNULL([{COLUMN_MAP.get(key)}], 0)" for key in all_inward_pcs_keys if key in COLUMN_MAP])
                
                all_inward_weight_keys = [key for _, key, _ in slot_keys]
                sum_weight_query = " + ".join([f"ISNULL([{COLUMN_MAP.get(key)}], 0)" for key in all_inward_weight_keys if key in COLUMN_MAP])

                recalculate_sql = f"""
                    UPDATE {TABLE1_NAME} SET 
                        [{COLUMN_MAP['Total Inward']}] = ({sum_pcs_query}),
                        [{COLUMN_MAP['Balance Pcs']}] = ISNULL([{COLUMN_MAP['Outward PCs']}], 0) - ({sum_pcs_query}),
                        [{COLUMN_MAP['Balance Weight']}] = ISNULL([{COLUMN_MAP['Outward Weight']}], 0) - ({sum_weight_query})
                    WHERE [{COLUMN_MAP['Sl# No']}] = ?"""
                cursor.execute(recalculate_sql, target_sl_no)
                
                return jsonify({"success": True, "message": f"Inward entry saved in slot {i} and totals updated!"})
        
        if not slot_found:
            return jsonify({"success": False, "message": "No available inward slots for this record."}), 400

    except Exception as e:
        print(f"❌ An unexpected error occurred during save: {e}")
        return jsonify({"success": False, "message": f"An internal error occurred: {e}"}), 500
    finally:
        if conn: conn.close()
@app.route('/api/add_new', methods=['POST'])
def add_new():
    """API endpoint to add a new processor or design."""
    # This function remains as you provided
    data = request.get_json()
    item_type = data.get('item_type')
    item_name = data.get('item_name', '').strip()
    if not item_type or not item_name:
        return jsonify({"success": False, "message": "Item type and name are required."}), 400
    conn = get_db_connection()
    if not conn:
        return jsonify({"success": False, "message": "Database connection failed."}), 500
    try:
        cursor = conn.cursor()
        sl_no_col = COLUMN_MAP['Sl# No']
        cursor.execute(f"SELECT MAX(CAST([{sl_no_col}] as INT)) FROM {TABLE1_NAME}")
        max_sl_no = cursor.fetchone()[0]
        next_sl_no = (max_sl_no or 0) + 1
        if item_type == 'processor':
            processor_column = COLUMN_MAP['Processor Name']
            cursor.execute(f"SELECT COUNT(*) FROM {TABLE1_NAME} WHERE [{processor_column}] = ?", item_name)
            if cursor.fetchone()[0] > 0:
                return jsonify({"success": False, "message": f"Processor '{item_name}' already exists."}), 409
            cursor.execute(f"INSERT INTO {TABLE1_NAME} ([{sl_no_col}], [{processor_column}]) VALUES (?, ?)", next_sl_no, item_name)
            cursor.execute("SELECT COUNT(*) FROM sys.columns WHERE Name = ? AND Object_ID = Object_ID(?)", item_name, TABLE2)
            if cursor.fetchone()[0] == 0:
                alter_sql = f"ALTER TABLE {TABLE2_NAME} ADD [{item_name}] FLOAT NULL"
                cursor.execute(alter_sql)
        elif item_type == 'design':
            design_col_t1 = COLUMN_MAP['Item Details']
            design_col_t2 = COLUMN_MAP['Row Labels']
            cursor.execute(f"SELECT COUNT(*) FROM {TABLE1_NAME} WHERE [{design_col_t1}] = ?", item_name)
            if cursor.fetchone()[0] > 0:
                return jsonify({"success": False, "message": f"Design '{item_name}' already exists."}), 409
            cursor.execute(f"INSERT INTO {TABLE1_NAME} ([{sl_no_col}], [{design_col_t1}]) VALUES (?, ?)", next_sl_no, item_name)
            cursor.execute(f"INSERT INTO {TABLE2_NAME} ([{design_col_t2}]) VALUES (?)", item_name)
        else:
            return jsonify({"success": False, "message": "Invalid item type specified."}), 400
        return jsonify({
            "success": True, 
            "message": f"Successfully added new {item_type}: {item_name}",
            "newItem": {"value": item_name, "text": item_name}
        }), 201
    except Exception as e:
        print(f"❌ Error adding new item: {e}")
        return jsonify({"success": False, "message": f"An internal error occurred: {e}"}), 500
    finally:
        if conn: conn.close()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)