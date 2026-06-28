from flask import Flask, render_template, request, jsonify
from datetime import datetime
import csv
import os

app = Flask(__name__)
#Block 1:App Startup & State Initialization
CSV_FILE = 'attendance_log.csv'
DIRECTORY_FILE = 'student database.csv'

# Initialize our dynamic attendance sheet with 5 tracked tracking metrics
if not os.path.exists(CSV_FILE):
    with open(CSV_FILE, mode='w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(['StudentID', 'StudentName', 'DeviceID', 'Timestamp', 'Major'])
#Block2: Auto ID suggestion
@app.route('/')
def check_in_page():
    return render_template('attendance.html')

@app.route('/get_id_by_name', methods=['POST'])
def get_id_by_name():
    data = request.get_json()
    search_name = data.get('name', '').strip().lower()
    
    if not search_name:
        return jsonify({"found": False})
        
    if os.path.exists(DIRECTORY_FILE):
        with open(DIRECTORY_FILE, mode='r', encoding='utf-8') as file:
            reader = csv.reader(file)
            next(reader, None)  # Skip row header: ID number,Name,Major
            
            for row in reader:
                if row and len(row) >= 3:
                    saved_id = row[0].strip()      
                    saved_name = row[1].strip()    
                    saved_major = row[2].strip()   
                    
                    if saved_name.lower() == search_name:
                        return jsonify({
                            "found": True, 
                            "id": saved_id,
                            "major": saved_major
                        })
                        
    return jsonify({"found": False})

#Block3: Data verification
@app.route('/save_to_csv', methods=['POST'])
def save_to_csv():
    data = request.get_json()
    student_id = data.get('id', '').strip()
    student_name = data.get('name', '').strip()
    device_id = data.get('device', '').strip()
    
    if not student_id or not student_name or not device_id:
        return jsonify({"status": "error", "message": "Missing required data"}), 400
        
    today_date = datetime.now().strftime('%Y-%m-%d')
    
    # --------------------------------------------------------
    # 🚀 BACKEND AUTOMATIC MAJOR LOOKUP (THE FIX)
    # --------------------------------------------------------
    matched_major = "Unknown Major" # Default backup value if database search fails
    
    if os.path.exists(DIRECTORY_FILE):
        with open(DIRECTORY_FILE, mode='r', encoding='utf-8') as file:
            db_reader = csv.reader(file)
            next(db_reader, None) # Skip Header: ID number,Name,Major
            
            for db_row in db_reader:
                if db_row and len(db_row) >= 3:
                    db_id = db_row[0].strip()
                    db_major = db_row[2].strip()
                    
                    # Match by the unique Student ID
                    if db_id == student_id:
                        matched_major = db_major
                        break # Found it! Stop searching the database.

    # Time detecting 
    if os.path.exists(CSV_FILE):
        with open(CSV_FILE, mode='r', encoding='utf-8') as file:
            reader = csv.reader(file)
            next(reader, None)
            
            for row in reader:
                if len(row) >= 4:
                    saved_device = row[2]  
                    csv_date = row[3][:10] 
                    
                    if saved_device == device_id and csv_date == today_date:
                        print(f"🛑 Security Block: Device token {device_id} attempted multiple scans today.")
                        return jsonify({
                            "status": "denied", 
                            "message": "Security Alert: This phone has already logged attendance for today's session!"
                        })

    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Write to log including the verified matched_major found directly by the backend
    with open(CSV_FILE, mode='a', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow([student_id, student_name, device_id, current_time, matched_major])
        
    print(f" Cloud Server Logged: {student_name} ({student_id}) | Major: {matched_major} via {device_id} at {current_time}")
    return jsonify({"status": "success"})

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=5000, threaded=True)
