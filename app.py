from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'clave_secreta_para_flash'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///clinica.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class Doctor(db.Model):
    __tablename__ = 'doctors'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    specialty = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    appointments = db.relationship('Appointment', backref='doctor', lazy=True)

class Patient(db.Model):
    __tablename__ = 'patients'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    appointments = db.relationship('Appointment', backref='patient', lazy=True)

class Appointment(db.Model):
    __tablename__ = 'appointments'
    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctors.id'), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    appointment_date = db.Column(db.DateTime, nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='scheduled')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/agendar', methods=['GET', 'POST'])
def agendar():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        doctor_id = request.form.get('doctor_id')
        date_str = request.form.get('date')
        description = request.form.get('description')

        # Buscar o crear paciente
        patient = Patient.query.filter_by(email=email).first()
        if not patient:
            patient = Patient(name=name, email=email, phone=phone)
            db.session.add(patient)
            db.session.commit()

        # Crear la cita
        appointment_date = datetime.strptime(date_str, '%Y-%m-%dT%H:%M')
        new_appointment = Appointment(
            doctor_id=doctor_id,
            patient_id=patient.id,
            appointment_date=appointment_date,
            description=description
        )
        db.session.add(new_appointment)
        db.session.commit()

        flash('¡Cita agendada con éxito!')
        return redirect(url_for('index'))

    doctors = Doctor.query.all()
    return render_template('agendar.html', doctors=doctors)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
