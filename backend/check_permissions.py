from flask import Flask, request, jsonify, render_template, redirect, url_for
import pyodbc
from datetime import datetime

app = Flask(__name__)

# --- Database Configuration ---
DB_SERVER = 'SHARISH\\INTERN_PROJECT'
DB_DATABASE = 'proj'
# --- CORRECTED TABLE NAME ---
# Reverting to 'dbo.Tracker$' as it is the most stable name found in the logs.
DB_TABLE_NAME = 'dbo.Tracker$' 

# --- Column Names ---
DB_ALL_COLUMN_NAMES = (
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
    """Establishes and returns a database connection."""
    try:
        conn = pyodbc.connect(CONNECTION_STRING)
        return conn
    except pyodbc.Error as ex:
        print(f"Database connection error: {ex}")
        return None

@app.route('/')
def home():
    """Redirects the root URL to the outward entry form."""
    return redirect(url_for('outward_form'))

@app.route('/outward', methods=['GET'])
def outward_form():
    """
    Serves the main outward entry form.
    If 'sl_no' is in the URL, it fetches that record's data.
    """
    sl_no_to_load = request.args.get('sl_no', type=int)
    record_data = {}
    
    if sl_no_to_load:
        conn = None
        try:
            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                # Using f-string to correctly handle table names with special characters
                select_cols = ", ".join([f'[{col}]' for col in DB_ALL_COLUMN_NAMES])
                sql = f"SELECT {select_cols} FROM [{DB_TABLE_NAME}] WHERE [{DB_ALL_COLUMN_NAMES[0]}] = ?"
                cursor.execute(sql, sl_no_to_load)
                row = cursor.fetchone()
                if row:
                    record_data = dict(zip(DB_ALL_COLUMN_NAMES, row))
                    # Format date for HTML input
                    if record_data['Date'] and isinstance(record_data['Date'], datetime):
                        record_data['Date'] = record_data['Date'].strftime('%Y-%m-%d')
        except Exception as e:
            print(f"Error fetching record {sl_no_to_load}: {e}")
        finally:
            if conn:
                conn.close()

    return render_template('outward.html', record_data=record_data)


@app.route('/api/save-record', methods=['POST'])
def save_record_api():
    """
    API endpoint to save data. Receives JSON from the frontend.
    Handles both INSERT and UPDATE operations.
    """
    data = request.get_json()
    if not data:
        return jsonify({"message": "Invalid data received."}), 400

    sl_no = data.get('slNo')
    conn = None

    try:
        conn = get_db_connection()
        if not conn:
            raise ConnectionError("Database connection failed.")
        
        cursor = conn.cursor()
        
        # Values from the frontend
        record_date = data.get('date')
        processor_name = data.get('processorName')
        item_details = data.get('itemDetails')
        outward_dc = data.get('outwardDcNumber')
        total_pcs = data.get('totalPcs')
        total_weight = data.get('totalWeight')

        if sl_no:
            # --- UPDATE existing record ---
            print(f"Attempting to UPDATE record for Sl# No: {sl_no} in table '{DB_TABLE_NAME}'")
            update_sql = f"""
                UPDATE [{DB_TABLE_NAME}] SET
                    [Date] = ?,
                    [Processor Name] = ?,
                    [Item Details] = ?,
                    [Outward DC #] = ?,
                    [Outward PCs] = ?,
                    [Outward Weight] = ?
                WHERE [Sl# No] = ?
            """
            cursor.execute(update_sql, record_date, processor_name, item_details, outward_dc, total_pcs, total_weight, sl_no)
            message = f"Record {sl_no} updated successfully."
            new_sl_no = sl_no
        else:
            # --- INSERT new record ---
            print(f"Attempting to INSERT new record into table '{DB_TABLE_NAME}'")
            insert_sql = f"""
                INSERT INTO [{DB_TABLE_NAME}] 
                    ([Date], [Processor Name], [Item Details], [Outward DC #], [Outward PCs], [Outward Weight])
                OUTPUT INSERTED.[Sl# No]
                VALUES (?, ?, ?, ?, ?, ?)
            """
            new_sl_no = cursor.execute(insert_sql, record_date, processor_name, item_details, outward_dc, total_pcs, total_weight).fetchval()
            message = f"New record created successfully with Sl# No: {new_sl_no}."
        
        conn.commit()
        return jsonify({"message": message, "slNo": new_sl_no}), 200

    except Exception as e:
        if conn:
            conn.rollback()
        print(f"❌ Error during database operation: {e}")
        return jsonify({"message": f"An internal error occurred: {e}"}), 500
    finally:
        if conn:
            conn.close()

# --- Run the Flask Application ---
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
