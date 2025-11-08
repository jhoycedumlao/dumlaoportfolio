from functools import partial
from calendar import c
from operator import le
from pickle import POP
from re import S
import re
import tkinter.messagebox as messagebox
from textwrap import indent
import tkinter
import customtkinter
from PIL import Image, ImageTk, ImageSequence
import threading
import sqlite3
import calendar
from datetime import datetime, timedelta

customtkinter.set_appearance_mode("dark")

import hashlib

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

conn = sqlite3.connect("TrackerExpiry.db")
cursor = conn.cursor()

# User table
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY,
    password TEXT NOT NULL,
    store_name TEXT NOT NULL
)
""")

# Category table
cursor.execute("""
CREATE TABLE IF NOT EXISTS Category (
    Category_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    Category_Name TEXT UNIQUE NOT NULL
)
""")

# Product table
cursor.execute("""
CREATE TABLE IF NOT EXISTS Product (
    Product_ID INTEGER PRIMARY KEY AUTOINCREMENT,
    Batch_No INTEGER,
    Product_Name TEXT NOT NULL,
    Product_Brand TEXT,
    Production DATE,
    Expiry DATE,
    Category_ID INTEGER,
    Shelf_Life_Days INTEGER,
    Status TEXT,
    username TEXT NOT NULL,
    FOREIGN KEY (Category_ID) REFERENCES Category(Category_ID)
)
""")

# Expired Products Table
cursor.execute("""
    CREATE TABLE IF NOT EXISTS expired_products (
        expired_id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER NOT NULL UNIQUE,
        disposal_status TEXT,
        disposal_date TEXT,        -- MM-DD
        FOREIGN KEY (product_id) REFERENCES Product(Product_ID)
    )
""")
conn.commit()

# Default categories
default_categories = [
    "Dairy Products", "Meat & Poultry", "Seafood", "Baked Goods",
    "Fruits & Vegetables", "Frozen Foods", "Snacks", "Seasonings", "Canned Goods",
    "Beverages", "Pet Food", "Others"
]

for cat in default_categories:
    cursor.execute("INSERT OR IGNORE INTO Category (Category_Name) VALUES (?)", (cat,))
conn.commit()

from datetime import datetime, timedelta

def calculate_shelf_life(expiry_date):
    today = datetime.today().date()
    return (expiry_date - today).days

def determine_status(days_left):
    if days_left <= 0:
        return "Expired"
    elif days_left <= 7:
        return "Expiring Soon"
    else:
        return "Active"

def check_for_expired_products():
    today_str = datetime.now().strftime('%Y-%m-%d')
    print("Checking for expired products...")

    # 1. Mark new expired products
    cursor.execute("""
        SELECT Product_ID FROM Product
        WHERE Expiry <= ? AND Status != 'Expired' AND username = ?
    """, (today_str, username_global))
    expired = cursor.fetchall()
    for row in expired:
        product_id = row[0]

        # Update product status to "Expired"
        cursor.execute("UPDATE Product SET Status='Expired' WHERE Product_ID=?", (product_id,))
        conn.commit()

    # 2. Ensure all expired products are in expired_products table
    cursor.execute("""
        SELECT Product_ID FROM Product
        WHERE Expiry <= ? AND username = ?
    """, (today_str, username_global))
    all_expired = cursor.fetchall()

    for row in all_expired:
        product_id = row[0]

        # Insert into expired_products only if not already present
        cursor.execute("SELECT 1 FROM expired_products WHERE product_id = ?", (product_id,))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO expired_products (product_id, disposal_status, disposal_date)
                VALUES (?, ?, ?)
            """, (product_id, "Pending Disposal", today_str))
            conn.commit()
            print(f"Marked product ID {product_id} as expired.")

        cursor.execute("""
        DELETE FROM expired_products
        WHERE product_id IN (
        SELECT ep.product_id FROM expired_products ep
        JOIN Product p ON ep.product_id = p.Product_ID
        WHERE p.Status != 'Expired' OR p.Expiry > ?
        )
        """, (today_str,))
        conn.commit()

    # 3. Update expiring soon statuses
    seven_days_from_now = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
    cursor.execute("""
        UPDATE Product SET Status='Expiring Soon'
        WHERE Expiry > ? AND Expiry <= ? AND Status NOT IN ('Expired', 'Expiring Soon') AND username = ?
    """, (today_str, seven_days_from_now, username_global))
    conn.commit()

def get_all_products():
    print("Fetching products for:", username_global)
    cursor.execute("""
        SELECT Product.Product_ID, Batch_No, Product_Name, Product_Brand, Production, Expiry, 
               Category.Category_Name, Shelf_Life_Days, Status
        FROM Product
        JOIN Category ON Product.Category_ID = Category.Category_ID
        WHERE username = ?
    """, (username_global,))
    return cursor.fetchall()

# Main application setup
app = customtkinter.CTk()
app.title("ExpiryTracker")

window_width = 1000
window_height = 640

screen_width = app.winfo_screenwidth()
screen_height = app.winfo_screenheight()

center_x = int((screen_width / 2) - (window_width / 2))
center_y = int((screen_height / 2) - (window_height / 2))

app.geometry(f"{window_width}x{window_height}+{center_x}+{center_y}")
app.resizable(False, False)

# Store name global variable
store_name_global = ""
username_global = ""
row_product_ids = {}
selected_expired_id = None

# Frame size
frame_width = 400
frame_height = 550

# Left frame, which contains the auth banner image
frame_left = customtkinter.CTkFrame(app, width=400, height=550, corner_radius=0, fg_color="#1a1a1a")
frame_left.place(relx=0.28, rely=0.5, anchor=tkinter.CENTER)

gif_frames = []

frame_delay = 100
frame_count = -1

gif_lb = tkinter.Label(master=frame_left, borderwidth=0, highlightthickness=0, bg="#1a1a1a")
gif_lb.pack(fill="both", expand=True, padx = 0, pady = 0)

def ready_gif():
    global frame_delay
    try:
        gif_file = Image.open("auth form gif banner.gif")

        for r in range(0, gif_file.n_frames):

            gif_file.seek(r)
            frame = gif_file.copy().convert("RGBA")

            resized = frame.resize((500, 680), Image.LANCZOS)
            new_frame = Image.new("RGBA", (500, 680), (0, 0, 0, 0))
            new_frame.paste(resized, (0, 0), resized)

            gif_frames.append(ImageTk.PhotoImage(new_frame))

        frame_delay = gif_file.info.get('duration', 100)
        app.after(0, play_gif)

    except Exception as e:
        print("Failed to load GIF:", e)

def play_gif():
    global frame_count

    if gif_frames:
        frame_count = (frame_count + 1) % len(gif_frames)
        gif_lb.configure(image=gif_frames[frame_count])
        gif_lb.image = gif_frames[frame_count]
        app.after(frame_delay, play_gif)

app.after(0, ready_gif)

# Sign Up Frame
signup_frame = customtkinter.CTkFrame(master=app, width=frame_width, height=frame_height, corner_radius=15)
signup_frame.pack_propagate(False)

# Log In Frame
login_frame = customtkinter.CTkFrame(master=app, width=frame_width, height=frame_height, corner_radius=15)
login_frame.place(relx=0.72, rely=0.5, anchor=tkinter.CENTER)
login_frame.pack_propagate(False)

# Homepage Frame
homepage_frame = customtkinter.CTkFrame(master=app, width=window_width, height=window_height, corner_radius=0)
homepage_frame.place_forget()
homepage_frame.pack_propagate(False)

homepage_bg_img = Image.open("homepage background.png").resize((window_width, window_height), Image.LANCZOS)
homepage_ctk_img = customtkinter.CTkImage(light_image=homepage_bg_img, dark_image=homepage_bg_img, size=(window_width, window_height))

# Background label inside homepage frame
homepage_bg_label = customtkinter.CTkLabel(homepage_frame, image=homepage_ctk_img, text="")
homepage_bg_label.place(x=0, y=0, relwidth=1, relheight=1)

def return_to_login():
    homepage_frame.place_forget()
    login_frame.place(relx=0.72, rely=0.5, anchor=tkinter.CENTER)

logout_button = customtkinter.CTkButton(
    master=homepage_frame,
    width=15,
    text="Log out",
    font=("Segoe UI", 12, "bold"),
    fg_color="transparent",
    text_color="white",
    hover_color="#333333",
    command=return_to_login
)
logout_button.place(x=916, y=37)

# Function(s) to switch between login and signup frames, etc.
def show_signup():
    login_frame.place_forget()
    signup_frame.place(relx=0.72, rely=0.5, anchor=tkinter.CENTER)

def show_login():
    signup_frame.place_forget()
    login_frame.place(relx=0.72, rely=0.5, anchor=tkinter.CENTER)

def login_user():
    username = login_username.get()
    password = login_password.get()
    hashed_pw = hash_password(password)

    cursor.execute("SELECT * FROM users WHERE username=? AND password=?", (username, hashed_pw))
    result = cursor.fetchone()

    if result:
        global store_name_global, username_global
        store_name_global = result[2]
        username_global = result[0]

        check_for_expired_products()
        show_expired_products()

        print("Logged in as:", username_global)
        cursor.execute("SELECT Product_Name, username FROM Product")
        print("Current products:", cursor.fetchall())

        welcome_label.configure(text=f"Welcome to ExpiryTracker, {store_name_global}!")
        login_frame.place_forget()
        homepage_frame.place(relx=0.5, rely=0.5, anchor=tkinter.CENTER)
        print("Logged in as:", username_global)
        rebuild_product_table()
        print("Added product for:", username_global)
    else:
        popup("Invalid username or password. Please try again.",
             title="Login Error")

def create_account():
    global store_name_global
    username = signup_username.get()
    password = signup_password.get()
    store = signup_store.get()

    if username and password and store:
        try:
            hashed_pw = hash_password(password)
            cursor.execute("INSERT INTO users (username, password, store_name) VALUES (?, ?, ?)", (username, hashed_pw, store))
            conn.commit()
            popup("Account created successfully!", on_close=show_login,
                 title="Success")
        except sqlite3.IntegrityError:
            popup("Username already exists. Please choose a different username.", title="Error")
    else:
        popup("Please fill in all fields.", title="Missing Information")

def popup(message, on_close=None, title="Info"):
    top = customtkinter.CTkToplevel(app)
    top.title(title)
    top.geometry("300x150")
    top.resizable(False, False)

    popup_width = 350
    popup_height = 150
    screen_width = app.winfo_screenwidth()
    screen_height = app.winfo_screenheight()
    x = int((screen_width / 2) - (popup_width / 2))
    y = int((screen_height / 2) - (popup_height / 2))
    top.geometry(f"{popup_width}x{popup_height}+{x}+{y}")

    top.attributes("-topmost", True)
    top.grab_set()
    top.focus_force()

    label = customtkinter.CTkLabel(top, text=message, font=("Segoe UI", 14), text_color="White", wraplength=320)
    label.pack(pady=30, padx=10)

    def close():
        top.destroy()
        if on_close:
            on_close()
    top.protocol("WM_DELETE_WINDOW", close)

def custom_confirm_popup(title, message):
    confirm_win = customtkinter.CTkToplevel(app)
    confirm_win.title(title)
    confirm_win.geometry("350x160")
    confirm_win.resizable(False, False)
    confirm_win.grab_set()

    label = customtkinter.CTkLabel(confirm_win, text=message, wraplength=320, font=("Segoe UI", 13))
    label.pack(pady=(20, 10), padx=15)

    response = {"value": None}

    def on_yes():
        response["value"] = True
        confirm_win.destroy()

    def on_no():
        response["value"] = False
        confirm_win.destroy()

    btn_frame = customtkinter.CTkFrame(confirm_win, fg_color="transparent")
    btn_frame.pack(pady=10)

    yes_btn = customtkinter.CTkButton(btn_frame, text="Yes", command=on_yes, width=100)
    yes_btn.pack(side="left", padx=10)

    no_btn = customtkinter.CTkButton(btn_frame, text="No", command=on_no, width=100)
    no_btn.pack(side="right", padx=10)

    confirm_win.wait_window()
    return response["value"]

def return_to_login():
    homepage_frame.place_forget()
    login_frame.place(relx=0.72, rely=0.5, anchor=tkinter.CENTER)

# Log In Frame UI
login_label = customtkinter.CTkLabel(master=login_frame, text="Log in to ExpiryTracker!", font=("Segoe UI", 28, "bold"))
login_label.place(x=43, y=120)

login_label2 = customtkinter.CTkLabel(master=login_frame, text="Please enter your credentials below.", font=("Segoe UI", 14))
login_label2.place(x=46, y=180)

login_username = customtkinter.CTkEntry(master=login_frame, width=311, placeholder_text="Enter your username")
login_username.place(x=46, y=225)

login_password = customtkinter.CTkEntry(master=login_frame, width=311, placeholder_text="Enter your password", show="*")
login_password.place(x=46, y=270)

login_button = customtkinter.CTkButton(master=login_frame, width=100, text="Login", font = ("Segoe UI", 14, "bold"), text_color="White", corner_radius=20, command = login_user)
login_button.place(x=148, y=340)

signup_link = customtkinter.CTkButton(master=login_frame, text="Don't have an account yet? Sign up here.", font=("Segoe UI", 12, "bold"), width = 200, height = 10, fg_color = "transparent", text_color="White", command = show_signup)
signup_link.place(x=82, y=405)

# Sign Up Frame UI
signup_label = customtkinter.CTkLabel(master=signup_frame, text="Sign up to ExpiryTracker!", font=("Segoe UI", 28, "bold"))
signup_label.place(x=34, y=100)

signup_label2 = customtkinter.CTkLabel(master=signup_frame, text="Please fill in the details below to create an account.", font=("Segoe UI", 14))
signup_label2.place(x=38, y=155)

signup_username = customtkinter.CTkEntry(master=signup_frame, width=320, placeholder_text="Choose a username")
signup_username.place(x=38, y=200)

signup_password = customtkinter.CTkEntry(master=signup_frame, width=320, placeholder_text="Create a password")
signup_password.place(x=38, y=240)

signup_store = customtkinter.CTkEntry(master=signup_frame, width=320, placeholder_text="Your store name (e.g., Dino Nuggets Mini Mart)")
signup_store.place(x=38, y=280)

create_button = customtkinter.CTkButton(master=signup_frame, text="Create Account", font = ("Segoe UI", 14, "bold"), width=150, text_color = "White", corner_radius = 20, command = create_account)
create_button.place(x=125, y=350)

back_button = customtkinter.CTkButton(master=signup_frame, text="Back to Login", font=("Segoe UI", 12, "bold"), fg_color="transparent", text_color="White", command = show_login)
back_button.place(x=129, y=420)

# Homepage Frame UI
# Welcome Label
welcome_label = customtkinter.CTkLabel(
    master=homepage_frame,
    text="",
    font=("Segoe UI", 24, "bold"),
    text_color="white"
)
welcome_label.place(x=30, y=30)

# Reset Table Function
def reset_table():
  update_disposal_button.place_forget()  # Hide the disposal button
  add_products_button.configure(state="normal")
  delete_products_button.configure(state="normal")
  rebuild_product_table()
  reset_table_highlights()

# Product Table Title and Frame + Reset Table Button
product_table_title = customtkinter.CTkButton(
    master=homepage_frame,
    text="Product List",
    font=("Segoe UI", 18, "bold"),
    width=10,
    height=25,
    text_color="white",
    fg_color="#1E3A5F",
    hover_color="#2F517F",
    corner_radius=10,
    command=reset_table
)
product_table_title.place(x=27, y=85)

product_table_frame = customtkinter.CTkScrollableFrame(
    master=homepage_frame,
    width=915,
    height=455,
    corner_radius=15,
    fg_color="#1E1E1E"
)
product_table_frame.place(x=27, y=122)

class DatePicker(customtkinter.CTkToplevel):
   def __init__(self, parent, date_entry_var, initial_date_str=None):
       super().__init__(parent)
       self.title("Select Date")
       self.geometry("280x200")
       self.resizable(False, False)
       self.grab_set()
       self.focus_force()
       self.attributes("-topmost", True)

       self.date_entry_var = date_entry_var

       if initial_date_str:
           try:
               self.current_date = datetime.strptime(initial_date_str, "%Y-%m-%d")
           except ValueError:
               self.current_date = datetime.now()
       else:
           self.current_date = datetime.now()
       self.selected_date = None

       self._create_widgets()
       self._update_calendar()

       self.update_idletasks()
       parent_x = parent.winfo_x()
       parent_y = parent.winfo_y()
       parent_width = parent.winfo_width()
       parent_height = parent.winfo_height()

       popup_width = self.winfo_width()
       popup_height = self.winfo_height()

       x = parent_x + (parent_width // 2) - (popup_width // 2)
       y = parent_y + (parent_height // 2) - (popup_height // 2)

       self.geometry(f"{popup_width}x{popup_height}+{x}+{y}")

   def _create_widgets(self):
       header_frame = customtkinter.CTkFrame(self, fg_color="transparent")
       header_frame.pack(pady=10)

       self.prev_month_button = customtkinter.CTkButton(header_frame, text="<", width=30, height=25, command=self._prev_month)
       self.prev_month_button.pack(side="left", padx=5)

       self.month_label = customtkinter.CTkLabel(header_frame, text="", font=("Segoe UI", 14, "bold"))
       self.month_label.pack(side="left", padx=5)

       self.year_button = customtkinter.CTkButton(header_frame, text="", font=("Segoe UI", 14, "bold"),fg_color="transparent", hover_color="#333333", command=self._show_year_picker)
       self.year_button.pack(side="left", padx=5)

       self.next_month_button = customtkinter.CTkButton(header_frame, text=">", width=30, height=25, command=self._next_month)
       self.next_month_button.pack(side="left", padx=5)

       days_of_week = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
       days_frame = customtkinter.CTkFrame(self, fg_color="transparent")
       days_frame.pack()

       for i, day in enumerate(days_of_week):
           label = customtkinter.CTkLabel(days_frame, text=day, font=("Segoe UI", 10, "bold"), width=30)
           label.grid(row=0, column=i, padx=2, pady=2)

       self.calendar_frame = customtkinter.CTkFrame(self, fg_color="transparent")
       self.calendar_frame.pack(pady=5)

   def _update_calendar(self):
       # JUYSI CALENDAR: Clear previous day buttons
       for widget in self.calendar_frame.winfo_children():
           widget.destroy()

       self.month_label.configure(text=self.current_date.strftime("%B"))
       self.year_button.configure(text=str(self.current_date.year))

       cal = calendar.Calendar()
       month_days = cal.monthdayscalendar(self.current_date.year, self.current_date.month)

       for week_num, week in enumerate(month_days):
           for day_num, day in enumerate(week):
               if day != 0:
                   date_obj = datetime(self.current_date.year, self.current_date.month, day).date()
                   button = customtkinter.CTkButton(
                       self.calendar_frame,
                       text=str(day),
                       width=30,
                       height=25,
                       command=lambda d=date_obj: self._select_date(d)
                   )
                   entry_date_str = self.date_entry_var.get()
                   if entry_date_str:
                       try:
                           entry_date_obj = datetime.strptime(entry_date_str, "%Y-%m-%d").date()
                           if entry_date_obj == date_obj:
                               button.configure(fg_color="#2F517F")
                       except ValueError:
                           pass
                   button.grid(row=week_num, column=day_num, padx=2, pady=2)
               else:
                   label = customtkinter.CTkLabel(self.calendar_frame, text="", width=30, height=25)
                   label.grid(row=week_num, column=day_num, padx=2, pady=2)

   def _show_year_picker(self):
       year_picker_win = customtkinter.CTkToplevel(self)
       year_picker_win.title("Select Year")
       year_picker_win.geometry("200x50")
       year_picker_win.resizable(False, False)
       year_picker_win.grab_set()
       year_picker_win.focus_force()
       year_picker_win.attributes("-topmost", True)

       self.update_idletasks()
       dp_x = self.winfo_x()
       dp_y = self.winfo_y()
       dp_width = self.winfo_width()
       dp_height = self.winfo_height()

       picker_width = year_picker_win.winfo_width()
       picker_height = year_picker_win.winfo_height()

       x = dp_x + (dp_width // 2) - (picker_width // 2)
       y = dp_y + (dp_height // 2) - (picker_height // 2)
       year_picker_win.geometry(f"{picker_width}x{picker_height}+{x}+{y}")

       current_year = self.current_date.year
       years = [str(y) for y in range(current_year - 50, current_year + 51)]

       year_var = tkinter.StringVar(value=str(current_year))
       year_combobox = customtkinter.CTkComboBox(year_picker_win, values=years, variable=year_var)
       year_combobox.pack(pady=20)

       def on_year_selected(selected_year):
           try:
               new_year = int(selected_year)
               self.current_date = self.current_date.replace(year=new_year)
               self._update_calendar()
               year_picker_win.destroy()
           except ValueError:
               pass

       year_combobox.configure(command=on_year_selected)

   def _prev_month(self):
       self.current_date = self.current_date.replace(day=1) - timedelta(days=1)
       self._update_calendar()

   def _next_month(self):
       if self.current_date.month == 12:
           self.current_date = self.current_date.replace(year=self.current_date.year + 1, month=1, day=1)
       else:
           self.current_date = self.current_date.replace(month=self.current_date.month + 1, day=1)
       self._update_calendar()

   def _select_date(self, date_obj):
       self.selected_date = date_obj
       self.date_entry_var.set(date_obj.strftime("%Y-%m-%d"))
       self.destroy()

# Buttons Functionalities
def add_product_popup():
    product_window = customtkinter.CTkToplevel(app)
    product_window.title("Add Product")
    product_window.geometry("300x500")
    product_window.resizable(False, False)
    product_window.grab_set()
    product_window.focus_force()
    product_window.attributes("-topmost", True)

    cursor.execute("SELECT Category_Name FROM Category")
    category_names = [row[0] for row in cursor.fetchall()]

    labels = ["Batch No.:", "Product Name:", "Brand:", "Category:", "Production Date (YYYY-MM-DD):", "Expiry Date (YYYY-MM-DD):"]

    entries = []

    for label_text in labels:
        label = customtkinter.CTkLabel(product_window, text=label_text)
        label.pack(pady=(10 if label_text == labels[0] else 5, 0))

        if label_text == "Category:":
            from tkinter import StringVar
            category_var = StringVar()
            category_dropdown = customtkinter.CTkComboBox(product_window, values=category_names, variable=category_var)
            category_dropdown.pack(pady=5)
            entries.append(category_dropdown)
        elif "Date" in label_text:
            date_frame = customtkinter.CTkFrame(product_window, fg_color="transparent")
            date_frame.pack(pady=5)

            date_var = tkinter.StringVar()
            calendar_button = customtkinter.CTkButton(date_frame, text="📅", width=30, height=28, command=lambda v=date_var: DatePicker(product_window, v, v.get()))
            calendar_button.pack(side="left", padx=(0, 5))

            date_entry = customtkinter.CTkEntry(date_frame, textvariable=date_var, state="readonly", width=120)
            date_entry.pack(side="left", fill="x", expand=False)

            entries.append(date_var)
        else:
            entry = customtkinter.CTkEntry(product_window)
            entry.pack(pady=5)
            entries.append(entry)

    def save_product():
        batch_no = entries[0].get()
        name = entries[1].get()
        brand = entries[2].get()
        category = entries[3].get()
        prod_date_str = entries[4].get()
        exp_date_str = entries[5].get()

        if all([batch_no, name, brand, category, prod_date_str, exp_date_str]):
            try:
                prod_date = datetime.strptime(prod_date_str, "%Y-%m-%d").date()
                exp_date = datetime.strptime(exp_date_str, "%Y-%m-%d").date()

                if exp_date < datetime.today().date():
                    popup("Cannot add an already expired product.", title="Error")
                    return

                shelf_days = calculate_shelf_life(exp_date)
                status = determine_status(shelf_days)

                cursor.execute("SELECT Category_ID FROM Category WHERE Category_Name=?", (category,))
                cat_row = cursor.fetchone()
                if not cat_row:
                    popup("Invalid category.", title="Error")
                    return
                category_id = cat_row[0]

                cursor.execute("""
                    INSERT INTO Product (Batch_No, Product_Name, Product_Brand, Production, Expiry, Category_ID, Shelf_Life_Days, Status, username)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    batch_no,
                    name,
                    brand,
                    prod_date.strftime('%Y-%m-%d'),
                    exp_date.strftime('%Y-%m-%d'),
                    category_id,
                    max(shelf_days, 0),
                    status,
                    username_global
                ))
                conn.commit()

                def safe_rebuild():
                    print("Refreshing list for:", username_global)
                    rebuild_product_table()

                app.after(100, safe_rebuild)

                product_window.destroy()
                print("Saving product for user:", username_global)

            except ValueError:
                popup("Invalid date format. Please select a date using the calendar.", title="Input Error")
            except Exception as e:
                popup(f"An error occurred while saving: {e}", title="Error")


    save_btn = customtkinter.CTkButton(product_window, text="Save Product", command=save_product, font=("Segoe UI", 13, "bold"), width=140, height=40, text_color="white")
    save_btn.pack(pady=20)

def edit_product_popup():
    global selected_product_index
    global row_product_ids

    if selected_product_index == None:
        popup("Please click a product row first.", title="Selection Required")
        return

    product_id = row_product_ids.get(selected_product_index)
    if not product_id:
        popup("Product ID not found.", title="Error")
        return

    try:
        cursor.execute("""
               SELECT Batch_No, Product_Name, Product_Brand, Production, Expiry, Category.Category_Name
               FROM Product
               JOIN Category ON Product.Category_ID = Category.Category_ID
               WHERE Product_ID = ? AND username = ?
           """, (product_id, username_global))
        product_data = cursor.fetchone()

        if not product_data:
            popup("Product not found or you do not have permission to edit it.", title="Error")
            return

        batch_no, name, brand, prod_date_str, exp_date_str, category_name = product_data

        edit_win = customtkinter.CTkToplevel(app)
        edit_win.title("Edit Product")
        edit_win.geometry("300x550")
        edit_win.grab_set()
        edit_win.focus_force()
        edit_win.attributes("-topmost", True)

        cursor.execute("SELECT Category_Name FROM Category")
        category_names = [row[0] for row in cursor.fetchall()]

        entries = []

        text_fields = [
            ("Batch No.:", batch_no),
            ("Product Name:", name),
            ("Brand:", brand)
        ]

        for label_text, val in text_fields:
            label = customtkinter.CTkLabel(edit_win, text=label_text)
            label.pack(pady=10)

            entry = customtkinter.CTkEntry(edit_win)
            entry.insert(0, val)
            entry.pack()
            entries.append(entry)

        label = customtkinter.CTkLabel(edit_win, text="Category:")
        label.pack(pady=6)
        category_var = tkinter.StringVar(value=category_name)
        category_dropdown = customtkinter.CTkComboBox(edit_win, values=category_names, variable=category_var)
        category_dropdown.pack(pady=5)

        date_fields = [
            ("Production Date (YYYY-MM-DD):", prod_date_str),
            ("Expiry Date (YYYY-MM-DD):", exp_date_str)
        ]

        for label_text, val in date_fields:
            label = customtkinter.CTkLabel(edit_win, text=label_text)
            label.pack(pady=10)

            date_frame = customtkinter.CTkFrame(edit_win, fg_color="transparent")
            date_frame.pack(pady=5)

            date_var = tkinter.StringVar(value=val)
            calendar_button = customtkinter.CTkButton(date_frame, text="📅", width=30, height=28, command=lambda v=date_var: DatePicker(edit_win, v, v.get())
            )
            calendar_button.pack(side="left", padx=(0, 5))

            date_entry = customtkinter.CTkEntry(date_frame, textvariable=date_var, state="readonly", width=120)
            date_entry.pack(side="left", fill="x", expand=False)

            entries.append(date_var)

        def save_changes():
            try:
                new_batch = entries[0].get()
                new_name = entries[1].get()
                new_brand = entries[2].get()
                new_prod_str = entries[3].get()
                new_exp_str = entries[4].get()
                new_category = category_var.get()

                if not all([new_batch, new_name, new_brand, new_prod_str, new_exp_str, new_category]):
                    popup("Please fill in all fields.", title="Missing Information")
                    return

                new_prod = datetime.strptime(new_prod_str, "%Y-%m-%d").date()
                new_exp = datetime.strptime(new_exp_str, "%Y-%m-%d").date()

                shelf_days = calculate_shelf_life(new_exp)
                status = determine_status(shelf_days)

                cursor.execute("SELECT Category_ID FROM Category WHERE Category_Name = ?", (new_category,))
                cat_row = cursor.fetchone()
                if not cat_row:
                    popup("Category not found.", title="Error")
                    return
                category_id = cat_row[0]

                cursor.execute("""
                       UPDATE Product
                       SET Batch_No=?, Product_Name=?, Product_Brand=?, Production=?, Expiry=?, Category_ID=?, Shelf_Life_Days=?, Status=?
                       WHERE Product_ID=?
                   """, (
                    new_batch,
                    new_name,
                    new_brand,
                    new_prod.strftime('%Y-%m-%d'),
                    new_exp.strftime('%Y-%m-%d'),
                    category_id,
                    max(shelf_days, 0),
                    status,
                    product_id
                ))
                conn.commit()

                check_for_expired_products()
                rebuild_product_table()
                edit_win.destroy()
            except ValueError:
                popup("Invalid date format. Please select a date using the calendar.", title="Input Error")
            except Exception as e:
                popup(f"An error occurred while saving changes: {e}", title="Error")

        save_button = customtkinter.CTkButton(edit_win, text="Save Changes", command=save_changes)
        save_button.pack(pady=20)

    except Exception as e:
        popup(f"Error: {str(e)}", title="Error")

# After popup() or custom_confirm_popup()
def open_disposal_status_popup():
    if selected_expired_id is None:
        popup("Please click an expired product row first.")
        return

    disposal_win = customtkinter.CTkToplevel(app)
    disposal_win.title("Update Disposal Status")
    disposal_win.geometry("300x145")
    disposal_win.grab_set()

    label = customtkinter.CTkLabel(disposal_win, text="Choose what to do with the product:")
    label.pack(pady=5)

    options = ["Disposed", "Donated", "Reused"]
    var = tkinter.StringVar()
    dropdown = customtkinter.CTkComboBox(disposal_win, values=options, variable=var)
    dropdown.set("Disposed")
    dropdown.pack(pady=10)

    def confirm_disposal():
        selected = var.get()
        today_str = datetime.now().strftime('%Y-%m-%d')
        cursor.execute("""
            UPDATE expired_products
            SET disposal_status = ?, disposal_date = ?
            WHERE expired_id = ?
        """, (selected, today_str, selected_expired_id))
        conn.commit()
        disposal_win.destroy()
        popup(f"Disposal status updated to: {selected}")
        show_expired_products()

    confirm_btn = customtkinter.CTkButton(disposal_win, text="Confirm", command=confirm_disposal)
    confirm_btn.pack(pady=10)


def delete_selected_product():
    global selected_product_index
    if selected_product_index is None:
        popup("No product selected for deletion.", title="Selection Required")
        return

    try:
        label = product_table_frame.grid_slaves(row=selected_product_index, column=1)[0]
        name = label.cget("text")

        label_exp = product_table_frame.grid_slaves(row=selected_product_index, column=4)[0]
        expiry_str = label_exp.cget("text")

        confirm = custom_confirm_popup("Confirm Deletion", f"Are you sure you want to delete:\n{name} (Expiry: {expiry_str})?")
        if not confirm:
            return

        cursor.execute("SELECT Product_ID FROM Product WHERE Product_Name=? AND Expiry=?", (name, expiry_str))
        product_id_to_delete = cursor.fetchone()
        if product_id_to_delete:
            product_id_to_delete = product_id_to_delete[0]
            cursor.execute("DELETE FROM expired_products WHERE product_id=?", (product_id_to_delete,))
            conn.commit()

        cursor.execute("DELETE FROM Product WHERE Product_Name=? AND Expiry=?", (name, expiry_str))
        conn.commit()
        selected_product_index = None
        rebuild_product_table()
    except Exception as e:
        popup(f"Error: {str(e)}", title="Error")

def search_product_popup():
    search_win = customtkinter.CTkToplevel(app)
    search_win.title("Search Product")
    search_win.geometry("300x150")
    search_win.resizable(False, False)
    search_win.grab_set()
    search_win.focus_force()
    search_win.attributes("-topmost", True)

    label = customtkinter.CTkLabel(search_win, text="Enter Keyword:")
    label.pack(pady=10)

    entry = customtkinter.CTkEntry(search_win)
    entry.pack(pady=5)

    def search():
        query = entry.get().lower()
        if not query:
            return

        cursor.execute("""
            SELECT Batch_No, Product_Name, Product_Brand, Production, Expiry,
                   Category.Category_Name, Shelf_Life_Days, Status
            FROM Product
            JOIN Category ON Product.Category_ID = Category.Category_ID
            WHERE username = ?
        """, (username_global,))

        results = cursor.fetchall()

        found_products = []
        for row in results:
            if any(query in str(value).lower() for value in row):
                found_products.append(row)

        # Clear and Rebuild table
        for widget in product_table_frame.winfo_children():
            widget.destroy()

        for col, header in enumerate(headers):
            label = customtkinter.CTkLabel(
                master=product_table_frame,
                text=header,
                font=("Segoe UI", 14, "bold"),
                text_color="White"
            )
            label.grid(row=0, column=col, padx=15, pady=5, sticky="w")

        global row_product_ids
        row_product_ids.clear()

        for row_index, product in enumerate(found_products, start=1):
            product_id = product[0]
            row_product_ids[row_index] = product_id

            display_values = product
            for col_index, value in enumerate(display_values):
                if col_index == 0:
                    anchor = "center"
                    sticky = "nsew"
                elif col_index == 6:
                    anchor = "e"
                    sticky = "e"
                else:
                    anchor = "w"
                    sticky = "w"

                label = customtkinter.CTkLabel(
                    master=product_table_frame,
                    text=value,
                    font=("Segoe UI", 12),
                    text_color="White",
                    anchor=anchor
                )
                label.grid(row=row_index, column=col_index, padx=16, pady=5, sticky=sticky)
                label.bind("<Button-1>", lambda e, r=row_index: on_row_click(r))

        if not found_products:
            popup("No products found.", title="No Results")

        search_win.destroy()

    btn = customtkinter.CTkButton(search_win, text="Search", font=("Segoe UI", 13, "bold"), command=search)
    btn.pack(pady=10)

def reset_table_highlights():
    for widget in product_table_frame.winfo_children():
        if isinstance(widget, customtkinter.CTkLabel):
            widget.configure(text_color="white")

# Store Selection Global Variable
selected_product_index = None

# Sample Data for Product Table
products = []

# Table Headers
headers = ["Batch No.", "Product Name", "Brand", "Production Date", "Expiry Date", "Category", "Shelf Life", "Status"]
for col, header in enumerate(headers):
    label = customtkinter.CTkLabel(
        master=product_table_frame,
        text=header,
        font=("Segoe UI", 14, "bold"),
        text_color="White"
    )
    label.grid(row=0, column=col, padx=21, pady=5, sticky="w")

# Table Rows
def on_row_click(row_index):
    global selected_product_index
    selected_product_index = row_index
    reset_table_highlights()
    # Highlight entire row
    for widget in product_table_frame.winfo_children():
        info = widget.grid_info()
        if info["row"] == row_index:
            widget.configure(text_color="#E19C00")

def rebuild_product_table():
    update_disposal_button.place_forget()  # Hide it here too
    add_products_button.configure(state="normal")
    edit_products_button.configure(state="normal", command=edit_product_popup)
    delete_products_button.configure(state="normal")
    global row_product_ids
    row_product_ids.clear()

    for widget in product_table_frame.winfo_children():
        widget.destroy()

    for col, header in enumerate(headers):
        label = customtkinter.CTkLabel(
            master=product_table_frame,
            text=header,
            font=("Segoe UI", 14, "bold"),
            text_color="White"
        )
        label.grid(row=0, column=col, padx=15, pady=5, sticky="w")

    rows = get_all_products()
    for row_index, row in enumerate(rows, start=1):
        product_id, batch_no, name, brand, prod, exp, category, shelf, status = row

        row_product_ids[row_index] = product_id

        product_display = (batch_no, name, brand, prod, exp, category, shelf, status)
        for col_index, value in enumerate(product_display):
            if col_index in [6]:
                anchor = "e"
                sticky = "e"
            elif col_index == 0:
                anchor = "center"
                sticky = "nsew"
            else:
                anchor = "w"
                sticky = "w"

            label = customtkinter.CTkLabel(
                master=product_table_frame,
                text=value,
                font=("Segoe UI", 12),
                text_color="White",
                anchor=anchor
            )
            label.grid(row=row_index, column=col_index, padx=16, pady=5, sticky=sticky)
            label.bind("<Button-1>", lambda e, r=row_index: on_row_click(r))

def show_expired_products():
    add_products_button.configure(state="disabled")
    edit_products_button.configure(state="disabled")
    delete_products_button.configure(state="disabled")
    for widget in product_table_frame.winfo_children():
        widget.destroy()

    expired_headers = ["Batch No.", "Product Name", "Expiry Date", "Disposal Date", "Disposal Status"]
    for col, header in enumerate(expired_headers):
        label = customtkinter.CTkLabel(
            master=product_table_frame,
            text=header,
            font=("Segoe UI", 14, "bold"),
            text_color="White"
        )
        label.grid(row=0, column=col, padx=15, pady=5, sticky="w")

    cursor.execute("""
        SELECT ep.expired_id, p.Batch_No, p.Product_Name, p.Expiry, ep.disposal_status, ep.disposal_date
        FROM expired_products ep
        JOIN Product p ON ep.product_id = p.Product_ID
        WHERE p.username = ?
    """, (username_global,))
    expired = cursor.fetchall()

    def update_disposal_status(expired_id, selected_status):
        today_str = datetime.now().strftime('%Y-%m-%d')
        cursor.execute("""
            UPDATE expired_products
            SET disposal_status = ?, disposal_date = ?
            WHERE expired_id = ?
        """, (selected_status, today_str, expired_id))
        conn.commit()
        popup(f"Updated to {selected_status}.", title="Status Updated")


    for row_index, row in enumerate(expired, start=1):
        expired_id, batch_no, name, expiry, status, disposal_date = row

        def on_expired_row_click(row_idx=row_index, eid=expired_id):
            global selected_expired_id
            selected_expired_id = eid
            reset_table_highlights()
            # Highlight the entire clicked row
            for widget in product_table_frame.grid_slaves(row=row_idx):
                if isinstance(widget, customtkinter.CTkLabel):
                    widget.configure(text_color="#E19C00")

        # All columns to display: Batch No, Name, Expiry, Disposal Date, Disposal Status
        values = [batch_no, name, expiry, disposal_date, status]
        for col_index, value in enumerate(values):
            if col_index == 0:
                label = customtkinter.CTkLabel(
                    master=product_table_frame,
                    text=value,
                    font=("Segoe UI", 12),
                    text_color="White",
                    anchor="center"
                )
                label.grid(row=row_index, column=col_index, padx=0, pady=0, sticky="nsew")
            else:  # Left-align others
                label = customtkinter.CTkLabel(
                    master=product_table_frame,
                    text=value,
                    font=("Segoe UI", 12),
                    text_color="White",
                    anchor="w"
                )
                label.grid(row=row_index, column=col_index, padx=16, pady=5, sticky="w")

            label.bind("<Button-1>", lambda e, row_idx=row_index, eid=expired_id: on_expired_row_click(row_idx, eid))

    update_disposal_button.place(x=655, y=85)

expired_products_button = customtkinter.CTkButton(
    master=homepage_frame,
    text="Expired Products",
    font=("Segoe UI", 18, "bold"),
    width=10,
    height=25,
    text_color="white",
    fg_color="#5A1E1E",
    hover_color="#7A2A2A",
    corner_radius=10,
    command=show_expired_products
)
expired_products_button.place(x=162, y=85)

add_products_button = customtkinter.CTkButton(
    master=homepage_frame,
    text="➕",
    font=("Segoe UI", 18, "bold"),
    width=10,
    height=25,
    fg_color="#355e3b",
    hover_color="#3f7245",
    corner_radius=10,
    command=add_product_popup
)
add_products_button.place(x=742, y=85)

edit_products_button = customtkinter.CTkButton(
    master=homepage_frame,
    text="📝",
    font=("Segoe UI", 18, "bold"),
    width=10,
    height=25,
    fg_color="#B8860B",
    hover_color="#D9A020",
    corner_radius=10,
    command=edit_product_popup
)
edit_products_button.place(x=802, y=85)

delete_products_button = customtkinter.CTkButton(
    master=homepage_frame,
    text="🚮",
    font=("Segoe UI", 18, "bold"),
    width=10,
    height=25,
    fg_color="#5A1E1E",
    hover_color="#7A2A2A",
    corner_radius=10,
    command=delete_selected_product
)
delete_products_button.place(x=862, y=85)

search_products_button = customtkinter.CTkButton(
    master=homepage_frame,
    text="🔍",
    font=("Segoe UI", 18, "bold"),
    width=10,
    height=25,
    fg_color="#1E3A5F",
    hover_color="#2F517F",
    corner_radius=10,
    command=search_product_popup
)
search_products_button.place(x=922, y=85)

update_disposal_button = customtkinter.CTkButton(
   master=homepage_frame,
   text="📝🚮",
   font=("Segoe UI", 18, "bold"),
   width=10,
   height=25,
   fg_color="#b34717",
   hover_color="#cc5520",
   corner_radius=10,
   command=open_disposal_status_popup
)
update_disposal_button.place_forget()  # Start hidden



app.mainloop()

