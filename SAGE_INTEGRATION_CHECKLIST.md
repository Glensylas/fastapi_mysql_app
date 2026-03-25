# Sage Integration - Complete Checklist

## Current Status

Your system currently uses **Cashbook Excel Export** (manual accounting):
- ✅ Payments exported to Excel at end-of-day
- ✅ No automatic accounting sync
- ✅ Flexible (works with any accounting software)

**To integrate Sage**, you need to decide:
- **Sage 50** (Desktop - local database)
- **Sage One** (Cloud - API available)
- **Sage 100** (Enterprise - requires integration)

---

## Option 1: Sage One (Recommended - Cloud)

### What You Need

1. **Sage One Account**
   - Create at: https://accounting.sageone.co.za
   - Subscribe to Sage One plan
   - Monthly cost: ~R200-500 depending on plan

2. **API Credentials**
   - API Key (generate in Sage One settings)
   - Company ID (from Sage One company profile)
   - Add to `.env` file

3. **Backend Changes**
   - Create `app/sage_one_integration.py` - API client
   - Add endpoints to sync bookings → Sage One
   - Update booking workflow to sync on creation

4. **Database Fields**
   - Add `sage_one_synced` (boolean)
   - Add `sage_one_invoice_id` (string)
   - Add `sage_one_customer_id` (string)

### Setup Steps

```bash
# 1. Create integration module
cat > app/sage_one_integration.py << 'EOF'
import requests
import os

class SageOneClient:
    def __init__(self):
        self.api_key = os.getenv("SAGE_ONE_API_KEY")
        self.company_id = os.getenv("SAGE_ONE_COMPANY_ID")
        self.base_url = "https://accounting.sageone.co.za/api/2.0.0"
    
    def create_customer(self, player_name: str, email: str, phone: str = ""):
        """Create customer in Sage One"""
        headers = {"Authorization": f"Bearer {self.api_key}"}
        data = {
            "Name": player_name,
            "Email": email,
            "Phone": phone,
            "CompanyId": self.company_id
        }
        response = requests.post(
            f"{self.base_url}/Customer",
            headers=headers,
            json=data
        )
        return response.json()
    
    def create_invoice(self, customer_id: str, amount: float, 
                      description: str, booking_id: int):
        """Create invoice in Sage One"""
        headers = {"Authorization": f"Bearer {self.api_key}"}
        data = {
            "CustomerId": customer_id,
            "InvoiceDate": datetime.now().isoformat(),
            "DueDate": datetime.now().isoformat(),
            "CompanyId": self.company_id,
            "LineItems": [{
                "Description": description,
                "UnitAmount": amount / 1.15,  # Exclude VAT
                "Quantity": 1,
                "TaxTypeId": 1  # VAT 15%
            }],
            "Reference": f"BOOKING-{booking_id}"
        }
        response = requests.post(
            f"{self.base_url}/TaxInvoice",
            headers=headers,
            json=data
        )
        return response.json()

sage_one = SageOneClient()
EOF

# 2. Update .env
echo "SAGE_ONE_API_KEY=your_key_here" >> .env
echo "SAGE_ONE_COMPANY_ID=your_company_id" >> .env

# 3. Update booking router
# Add sage sync on booking creation
```

### Key Files to Modify

- `app/routers/booking.py` - Add sync call
- `app/models.py` - Add sync fields to Booking table
- `requirements.txt` - Add `requests` library
- `.env` - Add credentials

### Migration Script

```bash
# Database migration
ALTER TABLE bookings ADD COLUMN sage_one_synced BOOLEAN DEFAULT 0;
ALTER TABLE bookings ADD COLUMN sage_one_invoice_id VARCHAR(100);
ALTER TABLE bookings ADD COLUMN sage_one_customer_id VARCHAR(100);
```

### Workflow with Sage One

```
Player Books
    ↓
Create Booking in GreenLink
    ↓
Automatically sync to Sage One:
  • Create Customer (if new)
  • Create Invoice
  • Store invoice ID in database
    ↓
Status: Synced ✓
    ↓
At end of day: Check Sage One for all transactions
```

---

## Option 2: Sage 50 Desktop (Local)

### What You Need

1. **Sage 50 Desktop License**
   - Local software (Windows/Mac)
   - Cost: ~R5000-10000 one-time + annual support
   - Local database (no cloud API)

2. **ODBC Connection**
   - Set up ODBC driver to Sage 50 database
   - Create connection string
   - Add to `.env`

3. **Direct Database Integration**
   - Query Sage 50 database directly
   - Insert GL transactions
   - No API required

4. **Backend Changes**
   - Create `app/sage_50_integration.py` - ODBC client
   - Add endpoints to write directly to Sage database
   - Handle transaction creation

### Setup Steps

```bash
# 1. Install ODBC driver
# Windows: Download ODBC driver for your Sage version
# Mac: Use pypyodbc

pip install pyodbc

# 2. Create integration
cat > app/sage_50_integration.py << 'EOF'
import pyodbc

class Sage50Client:
    def __init__(self, connection_string):
        self.conn = pyodbc.connect(connection_string)
        self.cursor = self.conn.cursor()
    
    def create_gl_transaction(self, account: str, amount: float, 
                             reference: str, description: str):
        """Insert into Sage 50 GL"""
        sql = """
            INSERT INTO SLTrans 
            (TYPE, ACCOUNT_REFERENCE, NET_AMOUNT, TAX_AMOUNT, 
             DEPARTMENT_CODE, PROJECT_REF, DETAILS)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        tax_amount = amount * 0.15
        self.cursor.execute(sql, (
            'IN', account, amount / 1.15, tax_amount,
            0, '', reference
        ))
        self.conn.commit()

sage_50 = Sage50Client(os.getenv("SAGE_50_CONNECTION_STRING"))
EOF

# 3. .env configuration
echo "SAGE_50_CONNECTION_STRING=Driver={Sage 50};DBQ=C:\\Sage\\...;..." >> .env
```

### Limitations

- Only works if Sage 50 is running on same network
- Requires ODBC setup
- No cloud sync
- Manual reconciliation still needed
- More complex setup

---

## Option 3: CSV/File Export to Sage (Current System)

### What You Have Now

✅ Excel export every day
✅ Manual import into Sage
✅ No API complexity
✅ Works with any accounting software

### Process

```
End of Day:
  1. Admin → Cashbook → Export CSV
  2. Open Excel file
  3. Sage One → Settings → Data Import
  4. Upload CSV/Excel
  5. Map columns
  6. Import complete
```

### Files Needed

Already complete:
- ✅ `app/routers/cashbook.py` - Export logic
- ✅ `frontend/admin.js` - Export button
- ✅ `frontend/admin.html` - Cashbook section

### Cost

Zero (use existing system)

---

## Comparison

| Feature | Sage One | Sage 50 | CSV Export |
|---------|----------|---------|------------|
| **Setup Time** | 1 hour | 2-3 hours | Already done |
| **Monthly Cost** | R200-500 | None (one-time) | R0 |
| **API/Cloud** | Yes | No | N/A |
| **Real-time Sync** | Yes | No | Manual daily |
| **Maintenance** | Low | Low | Minimal |
| **Complexity** | Medium | High | Low |
| **Best For** | Automated sync | Local desktop | Flexibility |

---

## Recommendation

**Go with Sage One if:**
- You want automatic daily sync
- You have internet connection
- You're okay with monthly Sage subscription
- You want real-time accounting updates

**Stick with CSV Export if:**
- You want zero setup complexity
- You manage finances daily anyway
- You want flexibility (any accounting software)
- You're price-conscious

---

## To Get Started with Sage One

### Step 1: Get API Key

1. Login to Sage One: https://accounting.sageone.co.za
2. Settings → Company Profile → API Keys
3. Create New API Key
4. Copy the key (only shown once!)

### Step 2: Get Company ID

1. Settings → Company Profile
2. Find "Company ID" number
3. Copy it

### Step 3: Update .env

```bash
SAGE_ONE_API_KEY=your_key_from_step1
SAGE_ONE_COMPANY_ID=your_company_id_from_step2
```

### Step 4: I'll Build the Integration

Once you have the credentials, I can:
1. Create `app/sage_one_integration.py`
2. Add database fields
3. Update booking workflow
4. Add admin UI to view sync status
5. Set up automatic daily sync

---

## What I Can Build For You

### Option A: Full Sage One Auto-Sync (Complete)
- Bookings automatically sync to Sage One
- Customers auto-created
- Invoices auto-created
- Admin dashboard shows sync status
- Estimated time: 2-3 hours
- Cost: Your Sage subscription only

### Option B: Semi-Automated (Hybrid)
- Keep CSV export
- Add button to "Sync to Sage One" 
- One-click import to Sage
- Manual control over what syncs
- Estimated time: 1-2 hours
- Cost: Your Sage subscription only

### Option C: Stay with CSV Export (Current)
- Continue daily Excel downloads
- Manual Sage import (5 minutes/day)
- Zero setup, zero cost
- Already working
- Estimated time: 0 hours
- Cost: R0

---

## Next Steps

1. **Decide**: Which option works for you?
2. **If Sage One**: Get API key + Company ID
3. **Tell me**: Which integration you want
4. **I'll build it**: Full implementation in a few hours

---

## Questions?

- **What's my current setup?** - CSV export (working)
- **Can I switch later?** - Yes, easily
- **Do I need to change my database?** - Only if you go with Sage One (add 3 fields)
- **Will my existing exports break?** - No, CSV stays the same
- **What if Sage integration fails?** - Falls back to CSV export

---

**Ready to integrate? Let me know which option you want!**
