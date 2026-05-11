import cv2
import os
import time
import datetime
import numpy as np
from PIL import Image
import data_handler

def check_haarcascadefile():
    exists = os.path.isfile("haarcascade_frontalface_default.xml")
    if not exists:
        return False
    return True

def push_frame_to_queue(im, frame_queue):
    if frame_queue:
        # Convert BGR to RGB for Tkinter/Pillow
        rgb_image = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
        # Empty the queue if full to always show the latest frame
        if frame_queue.full():
            try:
                frame_queue.get_nowait()
            except Exception:
                pass
        try:
            frame_queue.put_nowait(rgb_image)
        except Exception:
            pass

def TakeImages(student_id, name, stop_event=None, log_queue=None, frame_queue=None):
    if not check_haarcascadefile():
        if log_queue: log_queue.put(("ERROR", "haarcascade_frontalface_default.xml missing"))
        return False

    if not ((name.isalpha()) or (' ' in name)):
        if log_queue: log_queue.put(("ERROR", "Enter a valid name containing only letters"))
        return False

    serial = data_handler.get_student_count() + 1
    data_handler.assure_path_exists("TrainingImage/")
    
    cam = cv2.VideoCapture(0)
    harcascadePath = "haarcascade_frontalface_default.xml"
    detector = cv2.CascadeClassifier(harcascadePath)
    sampleNum = 0
    
    while True:
        if stop_event and stop_event.is_set():
            break
            
        ret, img = cam.read()
        if not ret:
            break
            
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = detector.detectMultiScale(gray, 1.3, 5)
        
        for (x, y, w, h) in faces:
            cv2.rectangle(img, (x, y), (x + w, y + h), (255, 0, 0), 2)
            sampleNum = sampleNum + 1
            # saving the captured face in the dataset folder TrainingImage
            cv2.imwrite("TrainingImage/" + name + "." + str(serial) + "." + student_id + '.' + str(sampleNum) + ".jpg", gray[y:y + h, x:x + w])
            
        push_frame_to_queue(img, frame_queue)
            
        if sampleNum > 100:
            break
            
    cam.release()
    
    # Send a blank frame to clear UI
    if frame_queue:
        push_frame_to_queue(np.zeros((480, 640, 3), dtype=np.uint8), frame_queue)
    
    if sampleNum > 0:
        data_handler.save_student_details(serial, student_id, name)
        if log_queue: log_queue.put(("SUCCESS", f"Images Taken for ID : {student_id}"))
        return True
    return False

def getImagesAndLabels(path):
    imagePaths = [os.path.join(path, f) for f in os.listdir(path)]
    faces = []
    Ids = []
    for imagePath in imagePaths:
        pilImage = Image.open(imagePath).convert('L')
        imageNp = np.array(pilImage, 'uint8')
        try:
            ID = int(os.path.split(imagePath)[-1].split(".")[1])
            faces.append(imageNp)
            Ids.append(ID)
        except Exception:
            pass
    return faces, Ids

def TrainImages(log_queue=None):
    if not check_haarcascadefile():
        if log_queue: log_queue.put(("ERROR", "haarcascade file missing"))
        return False
        
    data_handler.assure_path_exists("TrainingImageLabel/")
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    harcascadePath = "haarcascade_frontalface_default.xml"
    detector = cv2.CascadeClassifier(harcascadePath)
    
    faces, ID = getImagesAndLabels("TrainingImage")
    
    if not ID:
        if log_queue: log_queue.put(("ERROR", "No Registrations found. Please Register someone first."))
        return False
        
    try:
        recognizer.train(faces, np.array(ID))
    except Exception as e:
        if log_queue: log_queue.put(("ERROR", f"Error during training: {str(e)}"))
        return False
        
    recognizer.save("TrainingImageLabel/Trainner.yml")
    if log_queue: log_queue.put(("SUCCESS", "Profile Saved Successfully"))
    return True

def TrackImages(recognition_queue, stop_event, log_queue=None, frame_queue=None):
    if not check_haarcascadefile():
        if log_queue: log_queue.put(("ERROR", "haarcascade file missing"))
        return False

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    
    if os.path.isfile("TrainingImageLabel/Trainner.yml"):
        recognizer.read("TrainingImageLabel/Trainner.yml")
    else:
        if log_queue: log_queue.put(("ERROR", "Data Missing: Please click on Save Profile to reset data!"))
        return False
        
    df = data_handler.get_student_details()
    if df is None or df.empty:
        if log_queue: log_queue.put(("ERROR", "Details Missing: Students details are missing!"))
        return False
        
    harcascadePath = "haarcascade_frontalface_default.xml"
    faceCascade = cv2.CascadeClassifier(harcascadePath)
    cam = cv2.VideoCapture(0)
    font = cv2.FONT_HERSHEY_SIMPLEX
    
    recently_detected = {}
    recognition_start_times = {}
    last_seen_times = {}
    
    while True:
        if stop_event.is_set():
            break
            
        ret, im = cam.read()
        if not ret:
            break
            
        gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        faces = faceCascade.detectMultiScale(gray, 1.2, 5)
        
        current_time = time.time()
        
        for (x, y, w, h) in faces:
            cv2.rectangle(im, (x, y), (x + w, y + h), (225, 0, 0), 2)
            serial, conf = recognizer.predict(gray[y:y + h, x:x + w])
            
            if conf < 50:
                ts = time.time()
                date = datetime.datetime.fromtimestamp(ts).strftime('%d-%m-%Y')
                timeStamp = datetime.datetime.fromtimestamp(ts).strftime('%H:%M:%S')
                
                try:
                    aa = df.loc[df['SERIAL NO.'] == serial]['NAME'].values[0]
                    ID = df.loc[df['SERIAL NO.'] == serial]['ID'].values[0]
                    
                    display_text = str(aa)
                    
                    if display_text not in recently_detected or (current_time - recently_detected[display_text] > 10):
                        if display_text not in recognition_start_times:
                            recognition_start_times[display_text] = current_time
                            
                        last_seen_times[display_text] = current_time
                        
                        time_visible = current_time - recognition_start_times[display_text]
                        if time_visible >= 2.0:
                            recently_detected[display_text] = current_time
                            attendance_record = [str(ID), str(aa), str(date), str(timeStamp)]
                            recognition_queue.put(attendance_record)
                            del recognition_start_times[display_text]
                            del last_seen_times[display_text]
                            
                except IndexError:
                    display_text = "Unknown"
            else:
                display_text = "Unknown"
                
            cv2.putText(im, display_text, (x, y + h), font, 1, (255, 255, 255), 2)
            
            # Draw progress bar if currently being tracked for the 2-second window
            if display_text in recognition_start_times and display_text != "Unknown":
                time_visible = current_time - recognition_start_times[display_text]
                progress = min(1.0, time_visible / 2.0)
                bar_width = int(w * progress)
                # Draw a green progress bar under the name
                cv2.rectangle(im, (x, y + h + 10), (x + bar_width, y + h + 15), (0, 255, 0), -1)

        # Reset timer if face is lost for more than 0.5 seconds
        for name in list(recognition_start_times.keys()):
            if current_time - last_seen_times.get(name, current_time) > 0.5:
                del recognition_start_times[name]
                if name in last_seen_times:
                    del last_seen_times[name]
                    
        push_frame_to_queue(im, frame_queue)
            
    cam.release()
    
    # Send a blank frame to clear UI
    if frame_queue:
        push_frame_to_queue(np.zeros((480, 640, 3), dtype=np.uint8), frame_queue)
        
    return True
