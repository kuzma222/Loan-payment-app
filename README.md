# Loan Payment Service

## Quick Start with Docker

1. **Start the project**
```bash
docker-compose up --build
```

2. **Open in browser**
```
http://localhost:8000
```

## How to Use

### Create a Loan
1. Open `http://localhost:8000`
2. Fill in the form:
   - **Amount**: loan amount (e.g., 10000)
   - **Start Date**: DD-MM-YYYY format (e.g., 01-01-2025)
   - **Number of Payments**: how many payments (e.g., 12)
   - **Periodicity**: payment interval - `1d` (daily), `1w` (weekly), `1m` (monthly)
   - **Interest Rate**: annual rate as decimal (e.g., 0.12 for 12%)
3. Click "Create Loan"
4. View your payment schedule

### View Loan Details
- Click on any loan from the list
- See full payment schedule with dates and amounts

### Adjust Payment
1. Open loan details
2. Click "Adjust Payment"
3. Select payment number and enter reduction amount
4. Submit - interest will be recalculated automatically

## API Endpoints

**Create Loan**
```bash
POST http://localhost:8000/api/loans/
Content-Type: application/json

{
  "amount": "10000.00",
  "loan_start_date": "01-01-2025",
  "number_of_payments": 12,
  "periodicity": "1m",
  "interest_rate": "0.1200"
}
```

**Get Payment Schedule**
```bash
GET http://localhost:8000/api/loans/{loan_id}/schedule/
```

**Adjust Payment**
```bash
PATCH http://localhost:8000/api/loans/{loan_id}/payments/{payment_number}/adjust/
Content-Type: application/json

{
  "reduction_amount": "100.00"
}
```

## Stop

```bash
docker-compose down
```
