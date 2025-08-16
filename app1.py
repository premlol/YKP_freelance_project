from flask import Flask, request, redirect, url_for, render_template
import pyodbc
from datetime import datetime

app = Flask(__name__)

# --- Database Configuration ---
DB_SERVER = 'localhost'
DB_DATABASE = 'proj'          
DB_SCHEMA = 'dbo'            
DB_TABLE_NAME = 'Tracker'
# --- Column Names ---
# These must match the columns in your newly named table
DB_INSERT_COLUMN_NAMES = (
    'Date', 'Processor Name', 'Item Details', 'Outward DC #', 
    'Outward PCs', 'Outward Weight'
)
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

# --- Main Navigation Route ---

@app.route('/')
def navigation():
    """Renders the main navigation page."""
    return render_template('navigation.html')

# --- Outward Entry Routes ---

@app.route('/outward', methods=['GET'])
def outward():
    """Renders a blank form for a new outward entry."""
    status = request.args.get('status')
    message = request.args.get('message')
    return render_template('outward.html', status=status, message=message, record_data=None)

@app.route('/edit/<int:sl_no_param>', methods=['GET'])
def edit_record_form(sl_no_param):
    """Fetches a specific outward record and pre-fills the form for editing."""
    status = request.args.get('status')
    message = request.args.get('message')
    record_data = None
    conn = None
    try:
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            # The f-string formatting correctly puts brackets [] around the table name
            select_cols = ", ".join([f'[{col}]' for col in DB_ALL_COLUMN_NAMES])
            select_sql = f"SELECT {select_cols} FROM [{DB_TABLE_NAME}] WHERE [{DB_ALL_COLUMN_NAMES[0]}] = ?"
            cursor.execute(select_sql, sl_no_param)
            row = cursor.fetchone()

            if row:
                record_data = dict(zip(DB_ALL_COLUMN_NAMES, row))
                if record_data['Date'] and isinstance(record_data['Date'], datetime):
                    record_data['Date'] = record_data['Date'].strftime('%Y-%m-%d')
            else:
                status, message = 'error', f'Record with Sl# No. {sl_no_param} not found.'
    except Exception as e:
        print(f"Error fetching record: {e}")
        status, message = 'error', 'Error loading record.'
    finally:
        if conn: conn.close()

    return render_template('outward.html', status=status, message=message, record_data=record_data)

@app.route('/add-record', methods=['POST'])
def add_record():
    sl_no_str = request.form.get('slNo')
    record_date_str = request.form.get('date')
    processor_name = request.form.get('processorName')
    item_details = request.form.get('itemDetails')
    outward_dc_number_str = request.form.get('outwardDcNumber')

    total_added_pieces = 0
    total_added_weight_current_submission = 0.0
    try:
        outward_dc_number = int(outward_dc_number_str) if outward_dc_number_str else None
        record_date = record_date_str

        for i in range(1, 21):
            piece_str = request.form.get(f'bundle{i}Pieces')
            weight_str = request.form.get(f'bundle{i}Weight')
            if (piece_str and piece_str.strip() and float(piece_str) > 0) or \
               (weight_str and weight_str.strip() and float(weight_str) > 0.0):
                total_added_pieces += int(piece_str if piece_str and piece_str.strip() else '0')
                total_added_weight_current_submission += float(weight_str if weight_str and weight_str.strip() else '0.00')

    except (ValueError, TypeError) as ve:
        message = 'Invalid format for numbers or weights.'
        if sl_no_str:
            return redirect(url_for('edit_record_form', sl_no_param=sl_no_str, status='error', message=message))
        return redirect(url_for('outward', status='error', message=message))

    conn = None
    try:
        conn = get_db_connection()
        if not conn:
             raise ConnectionError("Failed to connect to the database.")

        cursor = conn.cursor()
        new_or_updated_sl_no = None

        if sl_no_str: # UPDATE
            sl_no = int(sl_no_str)
            new_or_updated_sl_no = sl_no
            
            cursor.execute(f"SELECT [{DB_ALL_COLUMN_NAMES[5]}], [{DB_ALL_COLUMN_NAMES[6]}] FROM [{DB_TABLE_NAME}] WHERE [{DB_ALL_COLUMN_NAMES[0]}] = ?", sl_no)
            existing_data = cursor.fetchone()

            if not existing_data:
                return redirect(url_for('outward', status='error', message=f'Record Sl# {sl_no} not found.'))

            existing_pcs = existing_data[0] or 0
            existing_weight = existing_data[1] or 0.0

            new_total_pcs = existing_pcs + total_added_pieces
            new_total_weight = float(existing_weight) + total_added_weight_current_submission

            update_sql = f"""UPDATE [{DB_TABLE_NAME}] SET [{DB_INSERT_COLUMN_NAMES[0]}] = ?, [{DB_INSERT_COLUMN_NAMES[1]}] = ?,
                [{DB_INSERT_COLUMN_NAMES[2]}] = ?, [{DB_INSERT_COLUMN_NAMES[3]}] = ?, [{DB_INSERT_COLUMN_NAMES[4]}] = ?,
                [{DB_INSERT_COLUMN_NAMES[5]}] = ? WHERE [{DB_ALL_COLUMN_NAMES[0]}] = ?"""
            cursor.execute(update_sql, record_date, processor_name, item_details, outward_dc_number, new_total_pcs, new_total_weight, sl_no)
            message_text = f'Record Sl# {sl_no} updated! New Totals - PCs: {new_total_pcs}, Weight: {new_total_weight:.2f}'
        else: # INSERT
            cols = ", ".join([f'[{col}]' for col in DB_INSERT_COLUMN_NAMES])
            placeholders = ", ".join(["?" for _ in DB_INSERT_COLUMN_NAMES])
            sql_insert = f"INSERT INTO [{DB_TABLE_NAME}] ({cols}) OUTPUT INSERTED.[{DB_ALL_COLUMN_NAMES[0]}] VALUES ({placeholders})"
            values = (record_date, processor_name, item_details, outward_dc_number, total_added_pieces, total_added_weight_current_submission)
            new_or_updated_sl_no = cursor.execute(sql_insert, values).fetchval()
            message_text = f'New record added with Sl# No. {new_or_updated_sl_no}!'

        conn.commit()
        if new_or_updated_sl_no:
            return redirect(url_for('edit_record_form', sl_no_param=new_or_updated_sl_no, status='success', message=message_text))
        return redirect(url_for('outward', status='success', message='Record processed.'))
    except (pyodbc.Error, ConnectionError) as ex:
        if conn: conn.rollback()
        message = f'Database error occurred: {ex}'
        if sl_no_str:
            return redirect(url_for('edit_record_form', sl_no_param=sl_no_str, status='error', message=message))
        return redirect(url_for('outward', status='error', message=message))
    finally:
        if conn: conn.close()

# --- Inward Entry Routes ---

@app.route('/inward', methods=['GET', 'POST'])
def inward():
    if request.method == 'GET':
        return render_template('inward.html', status=request.args.get('status'), message=request.args.get('message'))

    # POST method
    record_date = request.form.get('date')
    processor_name = request.form.get('processorName')
    item_details = request.form.get('itemDetails')
    filter_data = {"date": record_date, "processorName": processor_name, "itemDetails": item_details}
    
    dc_numbers = []
    conn = None
    try:
        conn = get_db_connection()
        if conn:
            cursor = conn.cursor()
            select_sql = f"""
                SELECT DISTINCT [{DB_ALL_COLUMN_NAMES[4]}] FROM [{DB_TABLE_NAME}]
                WHERE [{DB_ALL_COLUMN_NAMES[1]}] = ? AND [{DB_ALL_COLUMN_NAMES[2]}] = ? AND [{DB_ALL_COLUMN_NAMES[3]}] = ?
                ORDER BY [{DB_ALL_COLUMN_NAMES[4]}]
            """
            cursor.execute(select_sql, record_date, processor_name, item_details)
            rows = cursor.fetchall()
            dc_numbers = [row[0] for row in rows if row[0] is not None]
    except pyodbc.Error as ex:
        print(f"DB error finding DC numbers: {ex}")
        return render_template('inward.html', status='error', message='Database error occurred.')
    finally:
        if conn: conn.close()
    
    return render_template('inward.html', dc_numbers=dc_numbers, filter_data=filter_data)

@app.route('/save-inward', methods=['POST'])
def save_inward():
    """Placeholder to save inward data."""
    dc_number = request.form.get('outwardDcNumber')
    inward_pcs = request.form.get('inwardPcs')
    inward_weight = request.form.get('inwardWeight')
    
    # --- ADD YOUR DATABASE LOGIC HERE ---
    print(f"Received Inward Data: DC# {dc_number}, PCs: {inward_pcs}, Weight: {inward_weight}")

    return redirect(url_for('inward', status='success', message=f'Inward record for DC# {dc_number} saved!'))

# --- Run the Flask Application ---
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
