# FaceAttend — Employee Face Attendance System

A complete web app for employee registration and daily face-recognition attendance.

## What it does
- Admin login to manage the system
- Register employees with name, ID, and face photo
- Employees scan their face daily to mark attendance
- Admin dashboard shows who is present/absent today
- All data saved in a local SQLite database

---

## Setup (Step by Step for Beginners)

### Step 1 — Install Python
Download from https://python.org (version 3.9 or higher)
Make sure to check "Add Python to PATH" during install.

### Step 2 — Install system requirements (Windows)
face_recognition requires dlib. Install Visual Studio Build Tools first:
https://visualstudio.microsoft.com/visual-cpp-build-tools/
Select "C++ build tools" during install.

On Mac:
```
brew install cmake
```

On Ubuntu/Linux:
```
sudo apt-get install build-essential cmake libopenblas-dev liblapack-dev
```

### Step 3 — Install Python packages
Open a terminal in this folder and run:
```
pip install -r requirements.txt
```
This may take a few minutes (dlib takes time to compile).

### Step 4 — Run the app
```
python app.py
```

### Step 5 — Open in browser
Go to: http://localhost:5000

---

## Default Login
- Username: `admin`
- Password: `admin123`

Change this in the database or update app.py after first login.

---

## How to use

### Register an employee (admin only)
1. Log in as admin
2. Go to "Register Employee"
3. Fill in name and employee ID
4. Click "Take Photo" and look at camera
5. Click "Register Employee"

### Mark attendance (employees)
1. Go to http://localhost:5000/attendance-page (no login needed)
2. Click "Scan My Face"
3. System recognizes you and marks attendance with timestamp

### View attendance records (admin only)
1. Log in as admin
2. Dashboard shows today's present/absent count
3. Filter records by date
4. Switch to "All Employees" tab to manage employees

---

## File structure
```
attendance_app/
├── app.py              ← Main server code
├── requirements.txt    ← Python packages list
├── employees.db        ← Database (created automatically)
├── README.md
└── templates/
    ├── login.html      ← Admin login page
    ├── dashboard.html  ← Admin dashboard
    ├── register.html   ← Register employee page
    └── attendance.html ← Employee attendance page
```

---

## Troubleshooting

**"No face detected"** — Make sure there is good lighting and face is clearly visible.

**"Face not recognized"** — Register the employee again in better lighting.

**Camera not working** — Allow camera access in browser when prompted.

**Installation fails on Windows** — Make sure Visual Studio Build Tools are installed first.
