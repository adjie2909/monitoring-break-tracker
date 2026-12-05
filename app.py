import os
from io import BytesIO
from datetime import datetime
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from flask import Flask, request, jsonify, render_template, redirect, url_for, send_file
import openpyxl
from models import db, Employee, BreakLog, DIVISIONS

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    "pool_pre_ping": True,
    "pool_recycle": 300,
    "pool_size": 5,
    "max_overflow": 10
}

db.init_app(app)

with app.app_context():
    db.create_all()

def get_local_now():
    # Menggunakan waktu WITA (Asia/Makassar). Ubah ke Asia/Jakarta jika WIB.
    return datetime.now(ZoneInfo("Asia/Makassar")).replace(tzinfo=None)

@app.route('/')
def track_page():
    employees = Employee.query.filter_by(is_active=True).order_by(Employee.name.asc()).all()
    active_logs = BreakLog.query.join(Employee).filter(
        BreakLog.date == get_local_now().date(),
        BreakLog.status == 'ISTIRAHAT'
    ).order_by(BreakLog.break_out.asc()).all()
    
    return render_template(
        'track.html',
        divisions=DIVISIONS,
        employees=employees,
        active_logs=active_logs
    )

@app.route('/api/scan', methods=['POST'])
def handle_scan():
    data = request.get_json()
    name = data.get('name', '').strip()
    division = data.get('division', '').strip()
    post = data.get('security_post', 'Pos Utama')

    if not name or division not in DIVISIONS:
        return jsonify({'status': 'error', 'message': 'Nama karyawan dan divisi wajib diisi dengan benar'}), 400

    # Cari karyawan berdasarkan nama & divisi (case-insensitive)
    emp = Employee.query.filter(
        db.func.lower(Employee.name) == name.lower(),
        Employee.division == division,
        Employee.is_active == True
    ).first()

    # Jika belum ada di master, otomatis buatkan data karyawan baru
    if not emp:
        auto_nik = f"EMP-{int(datetime.now().timestamp())}"
        emp = Employee(nik=auto_nik, name=name.title(), division=division, is_active=True)
        db.session.add(emp)
        db.session.commit()

    now = get_local_now()
    today = now.date()

    # Cek apakah karyawan sedang dalam status ISTIRAHAT hari ini
    active_log = BreakLog.query.filter_by(
        employee_id=emp.id,
        date=today,
        status='ISTIRAHAT'
    ).first()

    if not active_log:
        # CATAT KELUAR ISTIRAHAT
        new_log = BreakLog(
            employee_id=emp.id,
            date=today,
            break_out=now,
            status='ISTIRAHAT',
            security_post=post
        )
        db.session.add(new_log)
        db.session.commit()
        return jsonify({
            'type': 'OUT',  # Tetap 'OUT' agar warna pop-up biru di track.html sesuai
            'name': emp.name,
            'division': emp.division,
            'time': now.strftime('%H:%M:%S'),
            'message': f'KELUAR istirahat pukul {now.strftime("%H:%M")}'
        })

    # Cegah double-submit dalam 2 menit
    diff_minutes = int((now - active_log.break_out).total_seconds() // 60)
    if diff_minutes < 2:
        return jsonify({'status': 'error', 'message': 'Data baru saja dicatat, tunggu beberapa saat'}), 429

    # CATAT MASUK KEMBALI
    log_status = 'OVERTIME' if diff_minutes > 60 else 'SELESAI ISTIRAHAT'
    active_log.break_in = now
    active_log.duration_minutes = diff_minutes
    active_log.status = log_status
    db.session.commit()

    return jsonify({
        'type': 'IN',
        'name': emp.name,
        'division': emp.division,
        'duration': diff_minutes,
        'log_status': log_status,
        'message': f'MASUK kembali (Durasi: {diff_minutes} menit)'
    })

@app.route('/dashboard')
def dashboard():
    now = get_local_now()
    date_str = request.args.get('date', now.strftime('%Y-%m-%d'))
    selected_division = request.args.get('division', '')

    try:
        filter_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        filter_date = now.date()

    query = BreakLog.query.join(Employee).filter(BreakLog.date == filter_date)
    if selected_division in DIVISIONS:
        query = query.filter(Employee.division == selected_division)

    logs = query.order_by(BreakLog.id.desc()).all()

    # Hitung karyawan yang masih ISTIRAHAT per divisi pada tanggal terpilih
    active_out_counts = {div: 0 for div in DIVISIONS}
    out_logs = BreakLog.query.join(Employee).filter(
        BreakLog.date == filter_date,
        BreakLog.status == 'ISTIRAHAT'
    ).all()
    for item in out_logs:
        if item.employee.division in active_out_counts:
            active_out_counts[item.employee.division] += 1

    employees = Employee.query.order_by(Employee.division, Employee.name).all()

    return render_template(
        'dashboard.html',
        logs=logs,
        filter_date=filter_date.strftime('%Y-%m-%d'),
        divisions=DIVISIONS,
        selected_division=selected_division,
        active_out_counts=active_out_counts,
        employees=employees
    )

@app.route('/employees/add', methods=['POST'])
def add_employee():
    name = request.form.get('name', '').strip()
    division = request.form.get('division', '').strip()

    if name and division in DIVISIONS:
        existing = Employee.query.filter(
            db.func.lower(Employee.name) == name.lower(),
            Employee.division == division
        ).first()
        if not existing:
            auto_nik = f"EMP-{int(datetime.now().timestamp())}"
            db.session.add(Employee(nik=auto_nik, name=name.title(), division=division))
            db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/export')
def export_excel():
    date_str = request.args.get('date', get_local_now().strftime('%Y-%m-%d'))
    filter_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    logs = BreakLog.query.join(Employee).filter(BreakLog.date == filter_date).order_by(BreakLog.id.asc()).all()

    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = f"Log_{date_str}"
    # Header diselaraskan dengan 8 kolom data di bawah
    ws.append(["No", "Tanggal", "Nama Karyawan", "Divisi", "Jam Keluar", "Jam Masuk", "Durasi (Menit)", "Status"])

    for idx, log in enumerate(logs, start=1):
        ws.append([
            idx,
            log.date.strftime('%Y-%m-%d'),
            log.employee.name,
            log.employee.division,
            log.break_out.strftime('%H:%M:%S') if log.break_out else "-",
            log.break_in.strftime('%H:%M:%S') if log.break_in else "-",
            log.duration_minutes if log.duration_minutes is not None else "-",
            log.status
        ])

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return send_file(output, download_name=f"Rekap_Istirahat_{date_str}.xlsx", as_attachment=True)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)