# campaign-accounting
A web application that connects to a MySQL database about campaign funds of congressional figures. Data is collected through the FEC.
## How to Run
1. Create a virtual environment and install dependencies through:
```pip install -r requirements.txt```

2. Configure the database connector through a local .env file with the following variables:
```
DB_USER=
DB_PASSWORD=
DB_HOST=
DATABASE=campaignFunds_db
```
4. Initialize the data by running:
``` python scripts/init_data.py```
5. Host the application:
``` python run.py```
