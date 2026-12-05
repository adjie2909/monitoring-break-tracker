from app import app
from models import db, Employee

samples = [
    {"nik": "EMP-001", "name": "Budi Santoso", "division": "Food"},
    {"nik": "EMP-002", "name": "Siti Aminah", "division": "Non Food"},
    {"nik": "EMP-003", "name": "Rudi Hartono", "division": "Perishable"},
    {"nik": "EMP-004", "name": "Andi Wijaya", "division": "Logistik 1"},
    {"nik": "EMP-005", "name": "Dewi Lestari", "division": "Logistik 2"},
    {"nik": "EMP-006", "name": "Rina Marlina", "division": "Member Service"},
    {"nik": "EMP-007", "name": "Fajar Pratama", "division": "Member Relation"},
]

with app.app_context():
    for s in samples:
        exists = Employee.query.filter_by(name=s["name"], division=s["division"]).first()
        if not exists:
            db.session.add(Employee(nik=s["nik"], name=s["name"], division=s["division"]))
    db.session.commit()
    print("Koneksi Supabase sukses! 7 data karyawan awal berhasil ditambahkan.")