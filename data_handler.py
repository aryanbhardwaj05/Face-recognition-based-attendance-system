import os
import csv
import pandas as pd
import datetime

def assure_path_exists(path):
    dir = os.path.dirname(path)
    if not os.path.exists(dir):
        os.makedirs(dir)

def get_password():
    assure_path_exists("TrainingImageLabel/")
    password_file = "TrainingImageLabel/psd.txt"
    if os.path.isfile(password_file):
        with open(password_file, "r") as tf:
            key = tf.read().strip()
            return key
    return None

def save_password(new_password):
    assure_path_exists("TrainingImageLabel/")
    with open("TrainingImageLabel/psd.txt", "w") as tf:
        tf.write(new_password)

def get_student_count():
    assure_path_exists("StudentDetails/")
    student_file = "StudentDetails/StudentDetails.csv"
    if not os.path.isfile(student_file):
        return 0
    try:
        df = pd.read_csv(student_file)
        return len(df)
    except Exception:
        # Fallback if csv is empty or malformed
        return 0

def save_student_details(serial, student_id, name):
    assure_path_exists("StudentDetails/")
    student_file = "StudentDetails/StudentDetails.csv"
    columns = ['SERIAL NO.', 'ID', 'NAME']
    
    # Check if file exists to write headers
    file_exists = os.path.isfile(student_file)
    
    with open(student_file, 'a+', newline='') as csvFile:
        writer = csv.writer(csvFile)
        if not file_exists:
            writer.writerow(columns)
        
        # Original code added empty columns, we are removing them to prevent KeyError
        row = [serial, student_id, name]
        writer.writerow(row)

def get_student_details():
    student_file = "StudentDetails/StudentDetails.csv"
    if os.path.isfile(student_file):
        try:
            return pd.read_csv(student_file)
        except pd.errors.EmptyDataError:
            pass
    return None

def save_attendance(attendance_data):
    # attendance_data should be a list/tuple: (ID, Name, Date, Time)
    assure_path_exists("Attendance/")
    date = attendance_data[2]
    attendance_file = f"Attendance/Attendance_{date}.csv"
    
    col_names = ['Id', 'Name', 'Date', 'Time']
    file_exists = os.path.isfile(attendance_file)
    
    with open(attendance_file, 'a+', newline='') as csvFile:
        writer = csv.writer(csvFile)
        if not file_exists:
            writer.writerow(col_names)
        writer.writerow(attendance_data)

def get_attendance(date):
    attendance_file = f"Attendance/Attendance_{date}.csv"
    if os.path.isfile(attendance_file):
        try:
            return pd.read_csv(attendance_file)
        except pd.errors.EmptyDataError:
            pass
    return None

def migrate_old_student_details():
    """Migrates old StudentDetails.csv which had empty columns causing KeyError."""
    student_file = "StudentDetails/StudentDetails.csv"
    if os.path.isfile(student_file):
        try:
            df = pd.read_csv(student_file)
            # If the old format is detected (columns like Unnamed)
            if any('Unnamed' in col for col in df.columns):
                # Keep only the valid columns if they exist
                valid_cols = []
                for col in df.columns:
                    if 'Unnamed' not in col and col.strip():
                        valid_cols.append(col)
                df = df[valid_cols]
                # Fix column names to match new standard
                col_mapping = {}
                for col in df.columns:
                    if 'SERIAL' in col.upper(): col_mapping[col] = 'SERIAL NO.'
                    elif 'ID' in col.upper(): col_mapping[col] = 'ID'
                    elif 'NAME' in col.upper(): col_mapping[col] = 'NAME'
                df = df.rename(columns=col_mapping)
                df.to_csv(student_file, index=False)
        except Exception:
            pass

# Run migration on load
migrate_old_student_details()
