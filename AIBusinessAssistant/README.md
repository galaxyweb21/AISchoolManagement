# AI Business Assistant

<p align="center">

<img src="https://img.shields.io/badge/Django-5.2-success?style=for-the-badge&logo=django">

<img src="https://img.shields.io/badge/Python-3.12-blue?style=for-the-badge&logo=python">

<img src="https://img.shields.io/badge/Bootstrap-5-purple?style=for-the-badge&logo=bootstrap">

<img src="https://img.shields.io/badge/Groq-AI-orange?style=for-the-badge">

<img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge">

</p>

---

## Intelligent Business Management Platform

AI Business Assistant is a modern business management platform designed to help small and medium-sized businesses simplify their daily operations using Artificial Intelligence.

The system combines business management tools with AI-powered insights to help business owners make better decisions, improve productivity and increase profitability.

Developed by **Galaxy Web**, this project is part of a long-term vision to build affordable software solutions for businesses, schools and organizations across Ghana and Africa.

---

# Vision

Our vision is to build intelligent software that understands businesses, provides practical solutions and contributes to the growth of Ghana's economy through digital innovation.

---

# Features

### Business Management

- Business Dashboard
- Business Profile Management
- Company Statistics
- Business Analytics
- AI Business Recommendations

### Sales Management

- Sales Recording
- Sales Reports
- Revenue Tracking
- Daily Sales Summary
- Monthly Sales Analysis

### Inventory Management

- Product Management
- Stock Tracking
- Low Stock Alerts
- Inventory Reports

### AI Assistant

- AI Business Insights
- Business Performance Analysis
- Intelligent Recommendations
- Decision Support
- Business Growth Suggestions

### User Management

- Secure Authentication
- Role-Based Access
- Password Management

### Reporting

- PDF Reports
- Printable Reports
- Business Analytics
- Sales Reports

---

# Technology Stack

| Backend | Frontend | Database | AI |
|---------|----------|----------|----|
| Django 5.2 LTS | Bootstrap 5 | SQLite (Local) / MySQL (Optional) | Groq AI |
| Django REST Framework | HTML5 | PostgreSQL (Production) | LLM |
| Python | CSS3 | | |

---

# Project Structure

```
AIBusinessAssistant/

│

├── accounts/

├── business/

├── dashboard/

├── inventory/

├── sales/

│

├── static/

├── templates/

├── media/

│

├── manage.py

├── requirements.txt

├── build.sh

├── render.yaml

└── README.md
```

---

# Modules

## Dashboard

Business overview with KPIs and analytics.

## Business

Manage business information and AI recommendations.

## Inventory

Manage products, stock levels and inventory reports.

## Sales

Record sales transactions and generate reports.

## Accounts

Authentication, user management and security.

---

# AI Capabilities

The platform integrates Artificial Intelligence to assist businesses with:

- Business insights
- Sales analysis
- Performance recommendations
- Growth suggestions
- Operational decision support

---

# Screenshots

Project screenshots will be added after deployment.

---

# Live Demo

Coming Soon

---

# Installation

Clone the repository.

```bash
git clone https://github.com/galaxyweb21/AIBusinessAssistant.git
```

Go into the project.

```bash
cd AIBusinessAssistant
```

Create a virtual environment.

Windows

```bash
python -m venv venv
venv\Scripts\activate
```

Linux / macOS

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies.

```bash
pip install -r requirements.txt
```

Create your local environment file from the safe example.

Windows:

```powershell
Copy-Item .env.example .env
```

Linux / macOS:

```bash
cp .env.example .env
```

Generate a private Django secret key and place it in `.env`:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

By default, local development uses SQLite and requires no database server. To use PostgreSQL, set `DATABASE_URL`. To use MySQL, set `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`, and install the optional `mysqlclient` driver.

Set `GROQ_API_KEY` to enable open-ended AI advice. Database-backed questions (such as current sales, inventory counts, low stock, and best sellers) can be answered directly from business records without a Groq key.

**Security:** Never commit or share your real `.env` file. It is intentionally excluded from project ZIP exports; keep your original credentials in a private local `.env` and use `.env.example` as the template.

Run migrations.

```bash
python manage.py migrate
```

Collect static files.

```bash
python manage.py collectstatic
```

Start the development server.

```bash
python manage.py runserver
```

Open your browser.

```
http://127.0.0.1:8000/
```

---

# Deployment

The project includes a Gunicorn/WhiteNoise deployment configuration and supports deployment on:

- Render
- Railway
- DigitalOcean
- Azure
- AWS
- VPS (Ubuntu + Nginx + Gunicorn)

---

# Roadmap

## Phase 1

- Production Deployment
- PostgreSQL
- AI Integration
- Live Demo
- Responsive UI refinements
- Tenant-scoped AI chat history
- Offline icon fallbacks

## Phase 2

- Financial Reports
- Customer Management
- Supplier Management
- Multi-Branch Support
- Notifications

## Phase 3

- Mobile Application
- AI Forecasting
- Predictive Analytics
- Voice Assistant
- Business Intelligence Dashboard

---

# Future Products

Galaxy Web is developing additional enterprise solutions including:

- School Management System
- Hospital Management System
- Hotel Management System
- POS System
- Payroll System
- Human Resource Management
- Inventory Management
- AI Business Intelligence Platform

---

# Contributing

Contributions, suggestions and improvements are welcome.

Please fork the repository and submit a Pull Request.

---

# License

This project is licensed under the MIT License.

---

# Developer

**Galaxy Web**

Building Intelligent Software for Africa.

Email: Coming Soon

Website: Coming Soon

GitHub:

https://github.com/galaxyweb21

---

## Acknowledgements

- Django
- Bootstrap
- Groq AI
- WhiteNoise
- ReportLab
- Open Source Community

---

> **"Software should not only automate work—it should help people make better decisions."**

**— Galaxy Web**