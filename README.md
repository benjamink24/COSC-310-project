# Food-Delivery Application

## Team Name: πthon

### Required Python Version

Python 3.10+

### Docker Setup

Install Docker Desktop with Docker Compose. From the repository root (the folder containing `docker-compose.yml`), build the frontend and backend images and run the test suite:

```bash
docker compose config
docker compose build --pull backend frontend
docker compose run --rm tests
```

Start the application:

```bash
docker compose up -d
docker compose ps
```

Open the frontend at http://127.0.0.1:5500. The backend health endpoint is http://127.0.0.1:8000/health, and API documentation is at http://127.0.0.1:8000/docs.

View logs and stop the containers with:

```bash
docker compose logs -f backend frontend
docker compose down
```

The backend JSON data is mounted from `project-root/data/` and persists when containers stop or are rebuilt. Avoid `docker compose down -v` unless you intend to remove Docker-managed volumes.

### Export Docker images for submission

Run these commands from the repository root (the outer folder containing
`docker-compose.yml`), not from the inner `project-root` folder. This creates
the two image archives and the teacher run guide in `docker-submission/`:

```powershell
docker compose build --pull backend frontend
New-Item -ItemType Directory -Force .\docker-submission
docker save --output .\docker-submission\cosc310-backend.tar cosc310-backend:local
docker save --output .\docker-submission\cosc310-frontend.tar cosc310-frontend:local
```

Submit both `.tar` files, [`docker-submission/docker-compose.yml`](./docker-submission/docker-compose.yml),
and [`docker-submission/README.md`](./docker-submission/README.md).
The backend archive includes a snapshot of `project-root/data/` from build time.

### Setup Instructions

Clone the repository:

````bash
git clone <https://github.com/benjamink24/COSC-310-project>

cd project-root

### Virtual-environment Instructions

```bash
python -m venv .venv
.venv\Scripts\activate

### Dependency Installations

pip install -r requirements.txt

### How to start the application

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

### Open a new terminal window

cd project-root

```bash
 python -m http.server 5500 --directory frontend

 ### open http://127.0.0.1:5500/

### API Endpoint Paths

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Checks whether the application is running |
| GET | `/docs` | Interactive API documentation |
| POST | `/restaurant-owners/register` | Creates a restaurant owner account and its restaurant |
| POST | `/restaurant-owners/login` | Authenticates an owner and returns a bearer session |
| GET | `/restaurant-owners/me` | Returns the authenticated owner and restaurant |
| GET | `/restaurant-owners/reports` | Returns the authenticated owner's restaurant report |
| POST | `/restaurant-owners/logout` | Revokes the authenticated owner session |
| POST | `/restaurant-owners/deactivate` | Deactivates the authenticated owner and restaurant |
| GET | `/restaurants` | Lists restaurants |
| POST | `/restaurants` | Creates a restaurant |
| PUT | `/restaurants/{rest_id}` | Updates a restaurant |
| GET | `/restaurants/{restaurant_id}` | Returns one restaurant |
| GET | `/restaurants/{restaurant_id}/menu` | Returns a restaurant's menu |
| GET | `/restaurants/{restaurant_id}/menu/{menu_item}` | Returns one menu item |
| POST | `/restaurants/{res_id}/menu` | Adds a menu item |
| PUT | `/restaurants/{res_id}/menu/{item_name}` | Updates a menu item |
| GET | `/restaurants/filter/{cuisine_type}` | Filters restaurants by cuisine |
| POST | `/customer/sign-up` | Creates a customer account |
| POST | `/customer/login` | Authenticates a customer and returns a bearer session |
| GET | `/customer/me` | Returns the authenticated customer's profile |
| PUT | `/customer/me` | Updates the authenticated customer's profile |
| POST | `/customer/logout` | Revokes the authenticated customer session |
| POST | `/customer/deactivate` | Deactivates the authenticated customer account |
| GET | `/cart/me` | Returns the authenticated customer's cart, or 404 when they have none |
| POST | `/cart/me/items` | Adds a menu item to the cart |
| PUT | `/cart/me/items/{item_name}` | Sets the quantity of a cart item |
| DELETE | `/cart/me/items/{item_name}` | Removes one item from the cart |
| DELETE | `/cart/me` | Deletes the authenticated customer's cart |
| POST | `/checkout/` | Turns the cart into a placed order and empties the cart |
| GET | `/checkout/history/me` | Lists the authenticated customer's past orders, oldest first |
| PUT | `/order/cancel` | Cancels the authenticated customer's order while it is still placed |
| PUT | `/order/update` | Marks a placed order as preparing |
| PUT | `/order/{order_id}/ready-for-delivery` | Marks a preparing order as ready for a driver |
| GET | `/order/active/restaurant/me` | Lists active orders for the authenticated owner's restaurant |
| GET | `/order/active/customer/me` | Lists the authenticated customer's active orders |
| GET | `/order/{order_id}` | Returns one of the authenticated customer's orders, including history |
| POST | `/driver/sign-up` | Creates a driver account |
| POST | `/driver/login` | Authenticates a driver and returns a bearer session |
| GET | `/driver/me` | Returns the authenticated driver's profile |
| PUT | `/driver/me` | Updates the authenticated driver's profile |
| POST | `/driver/logout` | Revokes the authenticated driver session |
| POST | `/driver/deactivate` | Deactivates the authenticated driver |
| GET | `/deliveries/restaurant/me/eligible` | Lists the restaurant's orders that still need a driver |
| GET | `/deliveries/restaurant/me/available-drivers` | Lists active drivers who are not on another delivery |
| GET | `/deliveries/restaurant/me` | Lists the restaurant's deliveries; optional `?status=` |
| GET | `/deliveries/driver/me` | Lists the authenticated driver's deliveries; optional `?status=` |
| GET | `/deliveries/customer/me` | Lists the authenticated customer's deliveries; optional `?status=` |
| POST | `/deliveries/` | Creates a pending delivery for an order that is ready for delivery |
| PUT | `/deliveries/{delivery_id}/driver` | Assigns a driver to a delivery |
| POST | `/deliveries/{delivery_id}/dispatch` | Marks an assigned delivery and its order as out for delivery |
| POST | `/deliveries/{delivery_id}/complete` | Marks a dispatched delivery delivered and its order completed |
| GET | `/deliveries/{delivery_id}/driver` | Returns the driver assigned to a customer's delivery |
| GET | `/deliveries/{delivery_id}/status` | Returns a customer's delivery status |
| PATCH | `/deliveries/{delivery_id}/status` | Updates a delivery's status |


### /docs Path
Interactive Swagger API documentation is available at:

http://127.0.0.1:8000/docs

### Location of Representative Data

project-root\data\restaurants.json
Restaurant owner accounts are persisted in `project-root\data\restaurant_owners.json`.
Owner and customer passwords are stored as salted PBKDF2 hashes. Restaurant updates, menu changes, cart, checkout, and customer profile routes require the bearer token returned by login. Sessions are held in memory and expire after one hour.

### How to run Tests

```bash
pytest

### Brief Repository Structure
project-root/
├── app/
│   ├── api/
│   │   └── routes/
│   ├── services/
│   ├── repositories/
│   ├── schemas/
│   ├── main.py
│   └── frontend/
├── data/
│   └── restaurants.json
├── tests/
├── scrum/
│   └── team-agreement.md
├── .gitignore
├── requirements.txt
└── README.md
````
