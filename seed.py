import os
from datetime import datetime, timezone
from bson import ObjectId

# Ensure we can load from current directory
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db, hash_password

def seed_database():
    with app.app_context():
        print("Connecting to database and clearing collections...")
        
        # Clear existing collections
        db.staff.delete_many({})
        db.alumni.delete_many({})
        db.contributions.delete_many({})
        
        print("Inserting Staff records...")
        # 1. Seeds Admin and Staff Users
        staff_data = [
            {
                'name': 'Administrator',
                'email': 'admin@measiit.edu.in',
                'phone': '9840012345',
                'password': hash_password('admin123'),
                'role': 'Admin',
                'status': 'approved',
                'created_at': datetime.now(timezone.utc)
            },
            {
                'name': 'Prof. Abdul Rahman',
                'email': 'staff@measiit.edu.in',
                'phone': '9840054321',
                'password': hash_password('staff123'),
                'role': 'Staff',
                'status': 'approved',
                'created_at': datetime.now(timezone.utc)
            },
            {
                'name': 'Dr. Fatima Beevi',
                'email': 'pending@measiit.edu.in',
                'phone': '9840099999',
                'password': hash_password('pending123'),
                'role': 'Staff',
                'status': 'pending',
                'created_at': datetime.now(timezone.utc)
            }
        ]
        db.staff.insert_many(staff_data)
        
        print("Inserting Alumni records...")
        # 2. Seeds Alumni
        # We can point their photos to placeholder avatars or seed images
        alumni_data = [
            {
                'rollnumber': 'IT202001',
                'name': 'Mohamed Asif',
                'batch': '2020',
                'email': 'asif.m@example.com',
                'phone': '9176012345',
                'employment_status': 'Employed',
                'designation': 'Senior Software Engineer',
                'company_name': 'Google',
                'company_location': 'Bangalore, India',
                'photo_url': '/static/uploads/default_avatar.png',
                'status': 'approved',
                'created_at': datetime.now(timezone.utc)
            },
            {
                'rollnumber': 'IT202022',
                'name': 'Fathima Zakir',
                'batch': '2020',
                'email': 'fathima.z@example.com',
                'phone': '9176054321',
                'employment_status': 'Employed',
                'designation': 'UX Researcher',
                'company_name': 'Microsoft',
                'company_location': 'Hyderabad, India',
                'photo_url': '/static/uploads/default_avatar.png',
                'status': 'approved',
                'created_at': datetime.now(timezone.utc)
            },
            {
                'rollnumber': 'IT202105',
                'name': 'Salman Faris',
                'batch': '2021',
                'email': 'salman.f@example.com',
                'phone': '9176099999',
                'employment_status': 'Employed',
                'designation': 'Cloud Consultant',
                'company_name': 'Amazon Web Services',
                'company_location': 'Chennai, India',
                'photo_url': '/static/uploads/default_avatar.png',
                'status': 'approved',
                'created_at': datetime.now(timezone.utc)
            },
            {
                'rollnumber': 'IT202118',
                'name': 'Zainab Begum',
                'batch': '2021',
                'email': 'zainab.b@example.com',
                'phone': '9884011111',
                'employment_status': 'Self-Employed',
                'designation': 'Co-Founder',
                'company_name': 'TechVertex Solutions',
                'company_location': 'Chennai, India',
                'photo_url': '/static/uploads/default_avatar.png',
                'status': 'approved',
                'created_at': datetime.now(timezone.utc)
            },
            {
                'rollnumber': 'IT202209',
                'name': 'Syed Musthafa',
                'batch': '2022',
                'email': 'syed.m@example.com',
                'phone': '9884022222',
                'employment_status': 'Higher Studies',
                'designation': 'MS in Computer Science Student',
                'company_name': 'National University of Singapore',
                'company_location': 'Singapore',
                'photo_url': '/static/uploads/default_avatar.png',
                'status': 'approved',
                'created_at': datetime.now(timezone.utc)
            }
        ]
        
        inserted_alumni = db.alumni.insert_many(alumni_data)
        alumni_ids = inserted_alumni.inserted_ids
        
        print("Inserting Alumni Contribution records...")
        # 3. Seeds Contributions linked to seeded Alumni
        contributions_data = [
            {
                'alumni_id': alumni_ids[0],  # Mohamed Asif
                'title': 'Sponsorship for College Technical Symposium (MINTPORT 2026)',
                'date': datetime(2026, 3, 15),
                'description': 'Main sponsor contribution towards students awards and infrastructure requirements.',
                'amount': 75000.0,
                'type': 'Financial Support',
                'created_at': datetime.now(timezone.utc)
            },
            {
                'alumni_id': alumni_ids[1],  # Fathima Zakir
                'title': 'Guest Lecture on Advanced User Experience Design',
                'date': datetime(2026, 4, 10),
                'description': 'Guided MCA and MSc students on modern wireframing and product design standards.',
                'amount': 0.0,
                'type': 'Guest Lecture / Mentorship',
                'created_at': datetime.now(timezone.utc)
            },
            {
                'alumni_id': alumni_ids[2],  # Salman Faris
                'title': 'AWS Cloud Placement Referrals',
                'date': datetime(2026, 5, 2),
                'description': 'Referred 4 graduates for AWS Associate Cloud DevOps engineering roles.',
                'amount': 0.0,
                'type': 'Placement Referral',
                'created_at': datetime.now(timezone.utc)
            },
            {
                'alumni_id': alumni_ids[3],  # Zainab Begum
                'title': 'Smart Board Donation to IT Laboratory',
                'date': datetime(2026, 5, 18),
                'description': 'Donated high definition smart screen for seminar and visual lecture usage.',
                'amount': 120000.0,
                'type': 'Infrastructure Aid',
                'created_at': datetime.now(timezone.utc)
            }
        ]
        db.contributions.insert_many(contributions_data)
        
        print("\n" + "="*50)
        print("       DATABASE SEEDING COMPLETED SUCCESSFULLY")
        print("="*50)
        print("Default Login credentials:")
        print(" - ADMIN:  admin@measiit.edu.in / admin123")
        print(" - STAFF:  staff@measiit.edu.in / staff123")
        print(" - PENDING:pending@measiit.edu.in / pending123")
        print("="*50 + "\n")

if __name__ == '__main__':
    seed_database()
