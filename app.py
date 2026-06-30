from flask import Flask, render_template, request, jsonify, send_file
from datetime import datetime
import csv
import os
import pyotp
import qrcode
import io

app = Flask(__name__)

# Block 1: App Startup & State Initialization
CSV_FILE = 'attendance_log.csv'
DIRECTORY_FILE = 'student database.csv'

# Initialize TOTP key rotation (Changes tokens every 15 seconds)
TOTP_SECRET = pyotp.random_base32()
totp = pyotp.TOTP(TOTP_SECRET, interval=15)

if not os.path.exists(CSV_FILE):
    with open(CSV_FILE, mode='w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(['StudentID', 'StudentName', 'DeviceID', 'Timestamp', 'Major'])

# --------------------------------------------------------
# 🆕 TEACHER PORTAL & QR ROUTE
# --------------------------------------------------------
@app.route('/teacher')
def teacher_page():
    """The route the teacher opens on the projector screen."""
    return render_template('teacher_screen.html')

@app.route('/attendance_qr.png')
def attendance_qr():
    """Generates the secure, live-updating QR code matrix."""
    current_token = totp.now()
    
    # ⚠️ REPLACE WITH YOUR LAPTOP'S ACTUAL LOCAL IP ADDRESS
    server_ip = "172.16.104.136" 
    
    # When scanned, this forces the student's phone to open the check-in URL
    qr_data = f"http://:5000/?token={current_token}"
    
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(qr_data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    img_io = io.BytesIO()
    img.save(img_io, 'PNG')
    img_io.seek(0)
    return send_file(img_io, mimetype='image/png', max_age=0)


# Block 2: Auto ID suggestion (Student Landing Page)
@app.route('/')
def check_in_page():
    # Capture the security token from the QR scan query string parameter
    scanned_token = request.args.get('token', '')
    
    # If a token was provided but it is stale/expired, block them instantly
    if scanned_token and not totp.verify(scanned_token, valid_window=1):
        return "<h1>Error: QR Code Expired!</h1><p>Please look at the projector screen and scan the active QR code.</p>", 400
        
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
            next(reader, None)
            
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

# Block 3: Data verification
@app.route('/save_to_csv', methods=['POST'])
def save_to_csv():
    data = request.get_json()
    student_id = data.get('id', '').strip()
    student_name = data.get('name', '').strip()
    device_id = data.get('device', '').strip()
    
    if not student_id or not student_name or not device_id:
        return jsonify({"status": "error", "message": "Missing required data"}), 400
        
    today_date = datetime.now().strftime('%Y-%m-%d')
    matched_major = "Unknown Major"
    
    if os.path.exists(DIRECTORY_FILE):
        with open(DIRECTORY_FILE, mode='r', encoding='utf-8') as file:
            db_reader = csv.reader(file)
            next(db_reader, None)
            
            for db_row in db_reader:
                if db_row and len(db_row) >= 3:
                    db_id = db_row[0].strip()
                    db_major = db_row[2].strip()
                    if db_id == student_id:
                        matched_major = db_major
                        break

    if os.path.exists(CSV_FILE):
        with open(CSV_FILE, mode='r', encoding='utf-8') as file:
            reader = csv.reader(file)
            next(reader, None)
            
            for row in reader:
                if len(row) >= 4:
                    saved_device = row[2]  
                    csv_date = row[3][:10] 
                    if saved_device == device_id and csv_date == today_date:
                        return jsonify({
                            "status": "denied", 
                            "message": "Security Alert: This phone has already logged attendance today!"
                        })

    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with open(CSV_FILE, mode='a', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow([student_id, student_name, device_id, current_time, matched_major])
        
    print(f" Cloud Server Logged: {student_name} ({student_id}) | Major: {matched_major}")
    return jsonify({"status": "success"})

if __name__ == '__main__':
    # Keep debug=True active to trace setup errors cleanly
    app.run(debug=True, host='0.0.0.0', port=5000, threaded=True)
