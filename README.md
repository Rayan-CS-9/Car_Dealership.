# Al-Shaqra Motors

Car dealership showroom and sales portal built with **Flask** and **MySQL**.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Database

```bash
mysql -u root -p < sql/car_dealership.sql
mysql -u root -p < sql/website_addon.sql
```

## Run

```bash
python app.py
```

Open `http://127.0.0.1:5050`.
