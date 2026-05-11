import customtkinter as ctk
import tkinter as tk
import tkinter.messagebox as mess
import tkinter.simpledialog as tsd
from tkinter import ttk
import time
import datetime
import threading
import queue
from PIL import Image, ImageTk
import data_handler
import backend

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class AttendanceApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Face Recognition Based Attendance System")
        self.geometry("1400x700")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_columnconfigure(2, weight=1)

        # Threading queues and events
        self.log_queue = queue.Queue()
        self.recognition_queue = queue.Queue()
        self.frame_queue = queue.Queue(maxsize=2)
        self.stop_event = threading.Event()
        
        self.tracking_thread = None
        self.training_thread = None
        self.taking_images_thread = None
        
        # Deduplication tracking for today
        self.attended_today_ids = set()

        # Header
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, columnspan=3, pady=(20, 0), sticky="n")

        self.header_label = ctk.CTkLabel(self.header_frame, text="Face Recognition Based Attendance System", font=ctk.CTkFont(size=28, weight="bold"))
        self.header_label.pack()

        self.date_time_label = ctk.CTkLabel(self.header_frame, text="", font=ctk.CTkFont(size=16))
        self.date_time_label.pack(pady=5)
        self.update_time()

        # Left Frame: Attendance History
        self.left_frame = ctk.CTkFrame(self)
        self.left_frame.grid(row=1, column=0, padx=20, pady=20, sticky="nsew")
        self.left_frame.grid_rowconfigure(2, weight=1)
        self.left_frame.grid_columnconfigure(0, weight=1)

        self.left_title = ctk.CTkLabel(self.left_frame, text="Attendance Log", font=ctk.CTkFont(size=20, weight="bold"))
        self.left_title.grid(row=0, column=0, pady=15)

        self.tree_frame = ctk.CTkFrame(self.left_frame)
        self.tree_frame.grid(row=2, column=0, padx=20, pady=10, sticky="nsew")
        self.tree_frame.grid_rowconfigure(0, weight=1)
        self.tree_frame.grid_columnconfigure(0, weight=1)

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Treeview", 
                        background="#2b2b2b",
                        foreground="white",
                        rowheight=25,
                        fieldbackground="#2b2b2b",
                        bordercolor="#343638",
                        borderwidth=0)
        style.map('Treeview', background=[('selected', '#1f538d')])
        style.configure("Treeview.Heading", background="#565b5e", foreground="white", font=('Arial', 10, 'bold'), borderwidth=0)
        style.layout("Treeview", [('Treeview.treearea', {'sticky': 'nswe'})])

        self.tv = ttk.Treeview(self.tree_frame, height=13, columns=('id', 'name', 'date', 'time'), show='headings')
        self.tv.column('id', width=80, anchor='center')
        self.tv.column('name', width=130, anchor='center')
        self.tv.column('date', width=100, anchor='center')
        self.tv.column('time', width=100, anchor='center')
        
        self.tv.heading('id', text='ID')
        self.tv.heading('name', text='NAME')
        self.tv.heading('date', text='DATE')
        self.tv.heading('time', text='TIME')
        self.tv.grid(row=0, column=0, sticky="nsew")

        self.scrollbar = ttk.Scrollbar(self.tree_frame, orient="vertical", command=self.tv.yview)
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.tv.configure(yscrollcommand=self.scrollbar.set)
        
        self.load_todays_attendance()

        # Middle Frame: Camera Feed & Approvals
        self.middle_frame = ctk.CTkFrame(self)
        self.middle_frame.grid(row=1, column=1, padx=10, pady=20, sticky="nsew")
        self.middle_frame.grid_rowconfigure(3, weight=1)
        self.middle_frame.grid_columnconfigure(0, weight=1)

        self.middle_title = ctk.CTkLabel(self.middle_frame, text="Live Camera & Approvals", font=ctk.CTkFont(size=20, weight="bold"))
        self.middle_title.grid(row=0, column=0, pady=10)
        
        # Camera display using standard Tkinter Label to prevent pyimage crash bug
        self.camera_label = tk.Label(self.middle_frame, text="[ Camera Offline ]", bg="black", fg="white", width=45, height=15)
        self.camera_label.grid(row=1, column=0, pady=10, padx=10)
        
        # Start/Stop Camera buttons
        self.cam_controls = ctk.CTkFrame(self.middle_frame, fg_color="transparent")
        self.cam_controls.grid(row=2, column=0, pady=5)
        
        self.btn_start_cam = ctk.CTkButton(self.cam_controls, text="Take Attendance", command=self.start_attendance_camera, fg_color="#2FA572", hover_color="#106A43", width=140)
        self.btn_start_cam.pack(side="left", padx=5)
        
        self.btn_stop_cam = ctk.CTkButton(self.cam_controls, text="Stop Camera", command=self.stop_all_cameras, fg_color="#d32f2f", hover_color="#9a0007", width=140)
        self.btn_stop_cam.pack(side="left", padx=5)

        self.pending_scroll = ctk.CTkScrollableFrame(self.middle_frame)
        self.pending_scroll.grid(row=3, column=0, padx=10, pady=10, sticky="nsew")
        
        self.pending_widgets = {}

        # Right Frame: New Registrations
        self.right_frame = ctk.CTkFrame(self)
        self.right_frame.grid(row=1, column=2, padx=20, pady=20, sticky="nsew")
        self.right_frame.grid_columnconfigure(0, weight=1)
        self.right_frame.grid_columnconfigure(1, weight=1)

        self.right_title = ctk.CTkLabel(self.right_frame, text="New Registration", font=ctk.CTkFont(size=20, weight="bold"))
        self.right_title.grid(row=0, column=0, columnspan=2, pady=15)

        self.lbl_id = ctk.CTkLabel(self.right_frame, text="Enter ID:", font=ctk.CTkFont(size=15))
        self.lbl_id.grid(row=1, column=0, pady=10, padx=20, sticky="w")
        
        self.entry_id = ctk.CTkEntry(self.right_frame, placeholder_text="ID", width=180)
        self.entry_id.grid(row=1, column=1, pady=10, padx=20, sticky="e")

        self.lbl_name = ctk.CTkLabel(self.right_frame, text="Enter Name:", font=ctk.CTkFont(size=15))
        self.lbl_name.grid(row=2, column=0, pady=10, padx=20, sticky="w")
        
        self.entry_name = ctk.CTkEntry(self.right_frame, placeholder_text="Name", width=180)
        self.entry_name.grid(row=2, column=1, pady=10, padx=20, sticky="e")

        self.btn_take_img = ctk.CTkButton(self.right_frame, text="Take Images", command=self.take_images, height=40, font=ctk.CTkFont(size=15, weight="bold"))
        self.btn_take_img.grid(row=3, column=0, columnspan=2, pady=20, padx=20, sticky="ew")

        self.btn_save_profile = ctk.CTkButton(self.right_frame, text="Save Profile", command=self.save_profile, height=40, font=ctk.CTkFont(size=15, weight="bold"), fg_color="#2FA572", hover_color="#106A43")
        self.btn_save_profile.grid(row=4, column=0, columnspan=2, pady=10, padx=20, sticky="ew")

        self.status_msg = ctk.CTkLabel(self.right_frame, text="Ready", font=ctk.CTkFont(size=14), text_color="yellow")
        self.status_msg.grid(row=5, column=0, columnspan=2, pady=10)

        # Bottom Bar
        self.bottom_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.bottom_frame.grid(row=2, column=0, columnspan=3, pady=10, sticky="ew")
        
        self.total_reg_label = ctk.CTkLabel(self.bottom_frame, text=f"Total Registrations: {data_handler.get_student_count()}", font=ctk.CTkFont(size=14))
        self.total_reg_label.pack(side="left", padx=20)

        self.btn_change_pass = ctk.CTkButton(self.bottom_frame, text="Change Password", command=self.change_password, width=120)
        self.btn_change_pass.pack(side="right", padx=10)

        self.btn_exit = ctk.CTkButton(self.bottom_frame, text="Exit", command=self.on_closing, fg_color="#d32f2f", hover_color="#9a0007", width=80)
        self.btn_exit.pack(side="right", padx=20)

        self.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Start queue polling
        self.poll_queues()

    def update_time(self):
        ts = time.time()
        date = datetime.datetime.fromtimestamp(ts).strftime('%d-%B-%Y')
        time_string = time.strftime('%H:%M:%S')
        self.date_time_label.configure(text=f"{date}  |  {time_string}")
        self.after(200, self.update_time)

    def restore_status_msg(self):
        self.status_msg.configure(text="Ready", text_color="yellow")

    def poll_queues(self):
        # Process log queue
        while not self.log_queue.empty():
            msg_type, msg = self.log_queue.get()
            if msg_type == "ERROR":
                mess.showerror("Error", msg)
            elif msg_type == "SUCCESS":
                self.status_msg.configure(text=msg, text_color="#2FA572")
                self.total_reg_label.configure(text=f"Total Registrations: {data_handler.get_student_count()}")
                self.after(3000, self.restore_status_msg)
            else:
                self.status_msg.configure(text=msg, text_color="yellow")

        # Process recognition queue
        while not self.recognition_queue.empty():
            record = self.recognition_queue.get()
            
            # Deduplication Check
            student_id = record[0]
            if student_id not in self.attended_today_ids:
                # Add to pending confirmation list so user can click Confirm
                self.add_pending_confirmation(record)

        # Process frame queue for the Embedded Camera
        while not self.frame_queue.empty():
            frame = self.frame_queue.get()
            if frame is not None:
                if frame.sum() == 0:
                    # Blank frame sent when camera stops
                    self.camera_label.configure(image="", width=45, height=15, text="[ Camera Offline ]")
                    self.camera_label.image = None
                else:
                    pil_image = Image.fromarray(frame).resize((320, 240))
                    # Use standard ImageTk to prevent CustomTkinter pyimage race condition
                    photo = ImageTk.PhotoImage(image=pil_image)
                    self.camera_label.configure(image=photo, width=320, height=240, text="")
                    self.camera_label.image = photo # keep a strong reference!

        self.after(30, self.poll_queues)

    def add_pending_confirmation(self, record):
        uid = record[0] # Using ID as the unique key in the pending dictionary
        
        if uid in self.pending_widgets:
            return # Already pending
            
        frame = ctk.CTkFrame(self.pending_scroll, fg_color="#333333")
        frame.pack(fill="x", pady=5, padx=5)
        
        info_label = ctk.CTkLabel(frame, text=f"ID: {record[0]} | {record[1]}\nTime: {record[3]}")
        info_label.pack(side="left", padx=10, pady=5)
        
        btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
        btn_frame.pack(side="right", padx=10, pady=5)
        
        btn_confirm = ctk.CTkButton(btn_frame, text="Confirm", width=60, fg_color="#2FA572", hover_color="#106A43",
                                    command=lambda r=record, f=frame, u=uid: self.confirm_attendance(r, f, u))
        btn_confirm.pack(side="top", pady=2)
        
        btn_reject = ctk.CTkButton(btn_frame, text="Reject", width=60, fg_color="#d32f2f", hover_color="#9a0007",
                                   command=lambda f=frame, u=uid: self.reject_attendance(f, u))
        btn_reject.pack(side="top", pady=2)
        
        self.pending_widgets[uid] = frame

    def confirm_attendance(self, record, frame, uid):
        student_id = record[0]
        
        # Double-check they weren't somehow confirmed while waiting
        if student_id not in self.attended_today_ids:
            # Save to CSV
            data_handler.save_attendance(record)
            # Add to local deduplication list
            self.attended_today_ids.add(student_id)
            # Update Treeview
            self.tv.insert('', 0, values=(record[0], record[1], record[2], record[3]))
            
        # Clean up the pending widget
        self.reject_attendance(frame, uid)
        
    def reject_attendance(self, frame, uid):
        if uid in self.pending_widgets:
            frame.destroy()
            del self.pending_widgets[uid]

    def stop_all_cameras(self):
        self.stop_event.set()
        self.status_msg.configure(text="Stopping cameras...", text_color="yellow")

    def take_images(self):
        student_id = self.entry_id.get()
        name = self.entry_name.get()
        
        if not student_id or not name:
            mess.showerror("Input Error", "Please enter both ID and Name")
            return
            
        self.stop_all_cameras() # Stop tracking if running
        time.sleep(0.5) # Give it a moment to release
        self.stop_event.clear()
        
        self.status_msg.configure(text="Taking Images...", text_color="yellow")
        self.taking_images_thread = threading.Thread(target=backend.TakeImages, args=(student_id, name, self.stop_event, self.log_queue, self.frame_queue))
        self.taking_images_thread.start()

    def save_profile(self):
        key = data_handler.get_password()
        if key is None:
            new_pas = tsd.askstring('Old Password not found', 'Please enter a new password below', show='*')
            if new_pas:
                data_handler.save_password(new_pas)
                mess.showinfo('Password Registered', 'New password was registered successfully!!')
            else:
                mess.showwarning('No Password Entered', 'Password not set!! Please try again')
            return
            
        password = tsd.askstring('Password', 'Enter Password', show='*')
        if password == key:
            self.status_msg.configure(text="Training Model. Please Wait...", text_color="yellow")
            self.training_thread = threading.Thread(target=backend.TrainImages, args=(self.log_queue,))
            self.training_thread.start()
        elif password is not None:
            mess.showerror('Wrong Password', 'You have entered wrong password')

    def start_attendance_camera(self):
        self.stop_all_cameras() # Stop any existing loops
        time.sleep(0.5)
        self.stop_event.clear()
        self.status_msg.configure(text="Tracking Attendance...", text_color="yellow")
        
        self.tracking_thread = threading.Thread(target=backend.TrackImages, args=(self.recognition_queue, self.stop_event, self.log_queue, self.frame_queue))
        self.tracking_thread.start()

    def load_todays_attendance(self):
        ts = time.time()
        date = datetime.datetime.fromtimestamp(ts).strftime('%d-%m-%Y')
        df = data_handler.get_attendance(date)
        
        if df is not None and not df.empty:
            for index, row in df.iterrows():
                sid = str(row['Id'])
                self.attended_today_ids.add(sid)
                self.tv.insert('', 'end', values=(sid, str(row['Name']), str(row['Date']), str(row['Time'])))

    def change_password(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Change Password")
        dialog.geometry("400x250")
        dialog.grab_set() 
        
        lbl_old = ctk.CTkLabel(dialog, text="Enter Old Password:")
        lbl_old.pack(pady=(20, 5))
        entry_old = ctk.CTkEntry(dialog, show="*")
        entry_old.pack(pady=5)
        
        lbl_new = ctk.CTkLabel(dialog, text="Enter New Password:")
        lbl_new.pack(pady=5)
        entry_new = ctk.CTkEntry(dialog, show="*")
        entry_new.pack(pady=5)
        
        def save_pass():
            old_p = entry_old.get()
            new_p = entry_new.get()
            key = data_handler.get_password()
            
            if key is None:
                data_handler.save_password(new_p)
                mess.showinfo('Success', 'Password saved successfully')
                dialog.destroy()
                return
                
            if old_p == key:
                if new_p:
                    data_handler.save_password(new_p)
                    mess.showinfo('Success', 'Password changed successfully')
                    dialog.destroy()
                else:
                    mess.showerror('Error', 'New password cannot be empty')
            else:
                mess.showerror('Error', 'Incorrect old password')
                
        btn_save = ctk.CTkButton(dialog, text="Save", command=save_pass)
        btn_save.pack(pady=15)

    def on_closing(self):
        self.stop_event.set()
        self.destroy()

if __name__ == "__main__":
    app = AttendanceApp()
    app.mainloop()
