# Invoicely MCP (Model Context Protocol) Server Documentation

**Version:** 1.0.0  
**Date:** May 7, 2026  
**Application:** Invoicely - India GST-Compliant Invoice Management System  
**Status:** Complete & Ready for Implementation

---

## 📋 Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Authentication & Security](#authentication--security)
4. [API Tools](#api-tools)
5. [Data Resources](#data-resources)
6. [Feature Categories](#feature-categories)
7. [Implementation Guide](#implementation-guide)
8. [Usage Examples](#usage-examples)
9. [Configuration](#configuration)
10. [Best Practices](#best-practices)

---

## Overview

### What is Invoicely?

Invoicely is a **cloud-based, GST-compliant invoice management system** designed for Indian SMBs (₹1-50Cr). It provides:

- **Invoicing**: Create, manage, and send invoices with automatic GST calculations
- **Recurring Billing**: Set up automatic invoice generation on schedules (Weekly, Monthly, Quarterly, Yearly)
- **Multi-tenant Architecture**: Isolated organizations with strict access control
- **Payment Integration**: Razorpay payment links, webhooks, and transaction tracking
- **Inventory Management**: Track stock movements, warehouse management, and GST-aware stock deductions
- **Compliance & Reporting**: GSTR-1 report generation, audit trails, activity logging
- **Communications**: Email and WhatsApp invoice delivery
- **Product Management**: Organize products by categories with HSN codes and tax rates

### MCP Server Purpose

The MCP server exposes Invoicely's full API suite as a standardized protocol for:
- **Claude AI Integration**: Enable Claude to read/write invoices, manage customers, process payments
- **Third-party Automation**: Let external tools automate invoice workflows via MCP
- **LLM-Powered Features**: Enable AI-driven insights, invoice summarization, payment analysis
- **Compliance Audit**: Expose audit logs and activity trails for compliance verification

### Key Statistics

| Metric | Value |
|--------|-------|
| **Total API Endpoints** | 19 routes |
| **Data Models** | 17 Prisma models |
| **MCP Tools** | ~40 tools (1 tool per CRUD operation) |
| **Supported Providers** | Razorpay, PAYTM, Stripe, Cashfree |
| **Multi-tenancy** | Yes (Organization-based isolation) |
| **Type Safety** | 100% TypeScript strict mode |
| **Rate Limiting** | Yes (Upstash Redis) |
| **Audit Logging** | Yes (ActivityLog model) |

---

## Architecture

### System Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                     MCP Server Layer                         │
│  (Exposes tools, resources, and capabilities)                │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────┴────────────────────────────────────────┐
│                  Next.js 16 API Routes                       │
│  (19 endpoints: /api/invoices, /api/recurring, etc.)        │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────┴────────────────────────────────────────┐
│              Business Logic Layer                            │
│  • GST Calculation (gst.ts)                                  │
│  • Inventory Management (inventory/*)                        │
│  • Invoice Utilities (invoice-utils.ts)                      │
│  • Recurring Processing (process-recurring-invoices.ts)      │
└────────────────────┬────────────────────────────────────────┘
                     │
┌────────────────────┴────────────────────────────────────────┐
│                Prisma ORM Layer                              │
│  • 17 Models (User, Organization, Invoice, etc.)            │
│  • PostgreSQL Database                                       │
│  • Automatic migrations                                      │
└─────────────────────────────────────────────────────────────┘
```

### Authentication Flow

```
┌─────────────┐
│   Client    │
└──────┬──────┘
       │ 1. POST /login with email + password
       │
       ├──→ getSession() checks userId cookie
       │
       │ 2. User fetched from DB with ownedOrgs
       │
       ├──→ verifyOrgAccess() validates org ownership
       │
       │ 3. organizationId extracted from user.ownedOrgs[0]
       │
       └──→ API request proceeds with strict org isolation
```

### Data Flow - Invoice Creation

```
Client Request
    │
    ├─→ validateRequestBody(createInvoiceSchema)
    │
    ├─→ verifyOrgAccess(user, organizationId)
    │
    ├─→ Resolve customer (by ID or create)
    │
    ├─→ computeInvoiceTotals(items, isInterState)
    │   └─→ Calculates CGST/SGST (intra-state) or IGST (inter-state)
    │
    ├─→ $transaction() {
    │   ├─→ prisma.invoice.create()
    │   ├─→ prisma.inventoryMovement.create() (if inventory enabled)
    │   └─→ prisma.activityLog.create() (audit trail)
    │}
    │
    └─→ Response: { id, invoiceNumber, status, total, ... }
```

---

## Authentication & Security

### Multi-Tenant Isolation

**Principle:** Every API operation must verify the user owns the organization before accessing data.

```typescript
// ✅ CORRECT PATTERN (All endpoints follow this)
const user = await getSession();
const organizationId = user?.ownedOrgs?.[0]?.id;

const orgAccess = verifyOrgAccess(user, organizationId);
if (!orgAccess.hasAccess) {
  return NextResponse.json(
    { error: orgAccess.error.message },
    { status: orgAccess.error.statusCode }
  );
}
const orgId = orgAccess.org.id;

// All DB queries include organizationId filter
const invoice = await prisma.invoice.findUnique({
  where: { id, organizationId: orgId }  // Both conditions!
});
```

### Security Headers (Global Middleware)

```typescript
// Applied to all requests via middleware.ts
X-Content-Type-Options: nosniff          // Prevent MIME-sniffing
X-Frame-Options: DENY                    // Prevent clickjacking
X-XSS-Protection: 1; mode=block          // XSS protection
Content-Security-Policy: default-src 'self' // Strict CSP
Strict-Transport-Security: max-age=31536000 // Force HTTPS
Referrer-Policy: strict-origin           // Privacy
Permissions-Policy: geolocation=(), microphone=(), camera=() // Block sensors
```

### Rate Limiting

Applies to sensitive operations. Implemented via Upstash Redis.

| Operation | Limit | Window |
|-----------|-------|--------|
| Login/Register | 10 attempts | 15 minutes |
| Payment Recording | 10 attempts | 15 minutes |
| Payment Link Generation | 10 attempts | 15 minutes |
| Email Sending | 10 attempts | 15 minutes |

**Check:**
```bash
# If rate limit hit, returns 429 with:
{ "error": "Too many requests. Try again in 847s." }
```

### Input Validation

All POST/PATCH operations use Zod schemas:

```typescript
// Prevents:
// - Invalid email formats
// - Missing required fields
// - Out-of-range numbers
// - Invalid state codes
// - Oversized payloads (5MB default)
```

### Error Handling

```typescript
// ✅ Client sees sanitized error (no internal details)
{ "error": "Invoice not found" }

// ✅ Server logs full details
console.error('[POST /api/invoices/[id]/payment]', {
  message: err.message,
  stack: err.stack,
  invoiceId: id,
  amount: payment.amount
});
```

---

## API Tools

MCP exposes 40+ tools organized by feature. Each tool represents one API operation.

### 1. INVOICE MANAGEMENT (6 tools)

#### `invoice_list`
Lists all invoices for the organization with filtering.

**Parameters:**
- `status` (optional): DRAFT | SENT | PARTIALLY_PAID | PAID | OVERDUE | CANCELLED
- `customerId` (optional): Filter by customer
- `limit` (default: 50): Pagination limit
- `offset` (default: 0): Pagination offset

**Returns:**
```typescript
{
  invoices: Invoice[],
  total: number,
  hasMore: boolean
}
```

**Example:**
```bash
POST /mcp/tools/invoke
{
  "tool": "invoice_list",
  "params": {
    "status": "SENT",
    "limit": 10
  }
}
```

---

#### `invoice_create`
Creates a new invoice.

**Parameters:**
```typescript
{
  invoiceNumber: string;           // "INV-001"
  issueDate: string;               // ISO datetime
  dueDate: string;                 // ISO datetime (must be > issueDate)
  customerNameOrId: string;        // Customer name or ID
  customerStateCode?: string;      // "MH" (2-char state code)
  customerEmail?: string;          // For auto-sending
  customerPhone?: string;          // For WhatsApp
  placeOfSupply?: string;          // State code if different from customer
  notes?: string;                  // Invoice notes
  items: Array<{
    description: string;           // Line item description
    hsnCode?: string;             // 8-digit HSN code
    quantity: number;             // Qty (positive)
    unitPrice: number;            // Price per unit
    taxRate: number;              // Tax % (0-100)
  }>;
}
```

**Returns:**
```typescript
{
  id: string;
  invoiceNumber: string;
  status: "DRAFT";
  subTotal: Decimal;
  cgstTotal: Decimal;
  sgstTotal: Decimal;
  igstTotal: Decimal;
  total: Decimal;
  items: InvoiceItem[];
  customer: Customer;
}
```

**Business Logic:**
- If customer doesn't exist, creates one automatically
- Calculates GST: IGST if inter-state, CGST+SGST if intra-state
- Deducts inventory if `inventoryTrackingEnabled`
- Creates activity log for audit trail

**Error Cases:**
- 400: Invalid dates (dueDate before issueDate)
- 400: Missing required fields
- 404: Customer not found (and can't create)
- 409: Duplicate invoice number

---

#### `invoice_get`
Retrieves a single invoice by ID.

**Parameters:**
```typescript
{
  id: string;  // Invoice ID
}
```

**Returns:** Full Invoice object with customer, items, payments, paymentLinks

---

#### `invoice_update`
Updates an invoice (only DRAFT, SENT, PARTIALLY_PAID).

**Parameters:**
```typescript
{
  id: string;
  invoiceNumber?: string;
  issueDate?: string;
  dueDate?: string;
  customerNameOrId?: string;
  items?: InvoiceItem[];
  notes?: string;
  placeOfSupply?: string;
}
```

**Restrictions:**
- Cannot update PAID or CANCELLED invoices
- Items are completely replaced (not merged)

**Returns:** Updated Invoice object

---

#### `invoice_delete`
Soft-deletes an invoice (only DRAFT status).

**Parameters:**
```typescript
{
  id: string;
}
```

**Restrictions:**
- Only DRAFT invoices can be deleted
- Cannot delete if payment exists

---

#### `invoice_change_status`
Changes invoice status with state machine validation.

**Parameters:**
```typescript
{
  id: string;
  status: "DRAFT" | "SENT" | "PARTIALLY_PAID" | "PAID" | "OVERDUE" | "CANCELLED";
}
```

**Allowed Transitions:**
```
DRAFT → SENT, CANCELLED
SENT → PARTIALLY_PAID, PAID, OVERDUE, CANCELLED
PARTIALLY_PAID → PAID, OVERDUE, CANCELLED
PAID → (terminal, no transitions)
OVERDUE → PAID, CANCELLED
CANCELLED → (terminal, no transitions)
```

**Automatic Updates:**
- Payment webhook (Razorpay) sets to PARTIALLY_PAID or PAID
- Cannot manually set PAID or PARTIALLY_PAID (payment system only)

---

### 2. CUSTOMER MANAGEMENT (3 tools)

#### `customer_list`
Lists all customers for the organization.

**Parameters:**
```typescript
{
  limit?: number;      // default: 50
  offset?: number;     // default: 0
  search?: string;     // Search by name/email
}
```

**Returns:**
```typescript
{
  customers: Customer[],
  total: number
}
```

---

#### `customer_create`
Creates a new customer.

**Parameters:**
```typescript
{
  name: string;                    // Required (1-255 chars)
  email?: string;                  // Valid email format
  phone?: string;                  // 10 digits
  gstin?: string;                  // 15 chars uppercase
  stateCode: string;               // Required, exactly 2 chars
  address?: string;                // Max 500 chars
  isRegistered?: boolean;          // GST registered? (default: false)
}
```

**Validations:**
- Phone: Must be 10 digits
- GSTIN: Must be 15 chars, uppercase, alphanumeric
- State Code: Exactly 2 characters, uppercase
- Duplicate check: Cannot create customer with same name

**Returns:** Customer object

---

#### `customer_update`
Updates customer details.

**Parameters:**
```typescript
{
  id: string;
  name?: string;
  email?: string;
  phone?: string;
  gstin?: string;
  stateCode?: string;
  address?: string;
  isRegistered?: boolean;
}
```

**Returns:** Updated Customer object

---

### 3. PAYMENT MANAGEMENT (4 tools)

#### `payment_record`
Records a payment against an invoice (manual or webhook-driven).

**Parameters:**
```typescript
{
  invoiceId: string;
  amount: number;                  // Positive amount in rupees
  method?: string;                 // "RAZORPAY" | "BANK_TRANSFER" | "CASH" | etc.
  notes?: string;                  // Payment notes
}
```

**Business Logic:**
- Checks invoice exists and org matches
- Validates amount doesn't exceed outstanding balance
- Uses TOLERANCE = 0.01 rupees for decimal comparisons
- Updates invoice status: DRAFT→SENT, SENT→PARTIALLY_PAID or PAID
- Creates activity log

**Rate Limiting:** 10/15min per org

**Returns:**
```typescript
{
  id: string;
  invoiceId: string;
  amount: Decimal;
  method: string;
  paymentDate: DateTime;
  status: "PARTIALLY_PAID" | "PAID";
}
```

**Errors:**
- 429: Rate limit exceeded
- 404: Invoice not found
- 400: Amount exceeds balance
- 400: Invoice already paid

---

#### `payment_link_create`
Generates a Razorpay payment link for an invoice.

**Parameters:**
```typescript
{
  invoiceId: string;
}
```

**Business Logic:**
- Checks invoice status (cannot create link for PAID invoices)
- Fetches Razorpay credentials from PaymentGatewayConfig
- Calculates outstanding balance
- Creates link via Razorpay API
- Optionally generates UPI QR code if org has UPI ID configured
- Updates invoice status to SENT

**Rate Limiting:** 10/15min per org

**Returns:**
```typescript
{
  shortUrl: string;          // Razorpay shortened URL
  upiQrData?: string;        // UPI QR data URI (if configured)
  alreadyExists?: boolean;   // If existing PENDING link found
}
```

---

#### `payment_webhook_process`
Processes Razorpay webhook (called by Razorpay, not by clients).

**Parameters:**
```typescript
{
  event: string;                   // "payment_link.paid"
  payload: {
    payment_link: {
      id: string;
      short_url: string;
      amount: number;              // in paise
      notes: { invoice_id: string; org_id: string; }
    };
    payment: {
      id: string;
      amount: number;
      method: string;
    };
  }
}
```

**Webhook Security:**
- Verifies HMAC signature (Razorpay secret)
- Prevents replay attacks via idempotent payment link tracking

**Automatic Actions:**
- Creates Payment record
- Updates Invoice status to PAID/PARTIALLY_PAID
- Triggers inventory deductions (if enabled)
- Creates activity log

---

#### `payment_gateway_config_upsert`
Configures payment gateway (Razorpay, Stripe, etc.).

**Parameters:**
```typescript
{
  provider: "RAZORPAY" | "PAYTM" | "STRIPE" | "CASHFREE";
  keyId: string;
  keySecret: string;
  webhookSecret: string;
  isActive: boolean;
}
```

**Returns:** PaymentGatewayConfig object

---

### 4. RECURRING INVOICE MANAGEMENT (5 tools)

#### `recurring_list`
Lists all recurring invoice schedules for the organization.

**Parameters:**
```typescript
{
  limit?: number;
  offset?: number;
  active?: boolean;  // Filter by active status
}
```

**Returns:**
```typescript
{
  recurring: RecurringInvoice[],
  total: number
}
```

---

#### `recurring_create`
Creates a new recurring invoice schedule.

**Parameters:**
```typescript
{
  customerId: string;
  title?: string;                           // e.g., "Monthly SaaS Billing"
  interval: "WEEKLY" | "MONTHLY" | "QUARTERLY" | "YEARLY";
  nextIssueDate: string;                    // ISO datetime
  endDate?: string;                         // Optional termination date
  dueDays: number;                          // Days after issue for due date (default: 30)
  autoSend: boolean;                        // Auto-email customer?
  notes?: string;
  items: Array<{
    description: string;
    hsnCode?: string;
    quantity: number;
    unitPrice: number;
    taxRate: number;
  }>;
}
```

**Business Logic:**
- Validates interval is in allowed set
- Ensures endDate > nextIssueDate (if provided)
- Computes GST totals for the recurring template
- Creates RecurringInvoice + RecurringInvoiceItems in transaction
- Creates activity log

**Returns:** RecurringInvoice object with items and customer

---

#### `recurring_get`
Retrieves a single recurring invoice schedule.

**Parameters:**
```typescript
{
  id: string;
}
```

**Returns:**
```typescript
{
  id: string;
  customerId: string;
  customer: Customer;
  title?: string;
  interval: string;
  nextIssueDate: DateTime;
  endDate?: DateTime;
  dueDays: number;
  autoSend: boolean;
  notes?: string;
  active: boolean;
  items: RecurringInvoiceItem[];
  generatedInvoices: Invoice[];  // Last 10 invoices
  subTotal: Decimal;
  total: Decimal;
}
```

---

#### `recurring_update`
Updates a recurring invoice schedule.

**Parameters:**
```typescript
{
  id: string;
  title?: string;
  interval?: string;
  nextIssueDate?: string;
  endDate?: string;
  dueDays?: number;
  autoSend?: boolean;
  notes?: string;
  items?: InvoiceItem[];
}
```

**Item Update Logic:**
- Deletes all existing RecurringInvoiceItems
- Creates new items from provided array
- Recomputes totals

**Returns:** Updated RecurringInvoice object

---

#### `recurring_toggle_active`
Pauses or resumes a recurring invoice schedule.

**Parameters:**
```typescript
{
  id: string;
  active: boolean;
}
```

**Returns:**
```typescript
{
  id: string;
  active: boolean;
  nextIssueDate: DateTime;
}
```

---

#### `recurring_manual_run`
Manually triggers invoice generation from a recurring schedule (for testing or catch-up).

**Parameters:**
```typescript
{
  id: string;
}
```

**Business Logic:**
- Does NOT advance nextIssueDate (cron's job)
- Generates Invoice with today as issueDate
- Copies items from RecurringInvoiceItems
- Creates activity log

**Returns:**
```typescript
{
  invoiceId: string;
  invoiceNumber: string;
  status: "DRAFT";
}
```

---

### 5. PRODUCT MANAGEMENT (3 tools)

#### `product_list`
Lists all products for the organization.

**Parameters:**
```typescript
{
  limit?: number;
  offset?: number;
  categoryId?: string;  // Filter by category
  search?: string;
}
```

**Returns:**
```typescript
{
  products: Product[],
  total: number
}
```

---

#### `product_create`
Creates a new product.

**Parameters:**
```typescript
{
  name: string;                    // Required
  description?: string;
  sku?: string;                    // Unique per org
  productKind: "GOOD" | "SERVICE";
  price: number;                   // Price per unit
  hsnCode?: string;                // 8-digit HSN code
  taxRate?: number;                // Default tax % (default: 18)
  unit?: string;                   // e.g., "pcs", "kg", "liters"
  categoryId?: string;
  imageUrls?: string[];
}
```

**Returns:** Product object

---

#### `product_update`
Updates product details.

**Parameters:** Similar to create (all fields optional)

**Returns:** Updated Product object

---

### 6. INVENTORY MANAGEMENT (4 tools)

#### `inventory_warehouse_list`
Lists all warehouses for the organization.

**Parameters:**
```typescript
{
  limit?: number;
  offset?: number;
}
```

**Returns:** Warehouse[] array

---

#### `inventory_stock_get`
Gets current stock levels for a product across warehouses.

**Parameters:**
```typescript
{
  productId: string;
}
```

**Returns:**
```typescript
{
  productId: string;
  productName: string;
  warehouses: Array<{
    warehouseId: string;
    warehouseName: string;
    quantityOnHand: Decimal;
    reorderPoint?: Decimal;
  }>
}
```

---

#### `inventory_movement_record`
Records a stock movement (adjustment, reorder, initial count).

**Parameters:**
```typescript
{
  productId: string;
  warehouseId: string;
  type: "ADJUSTMENT" | "INITIAL";
  quantity: Decimal;
  note?: string;
}
```

**Business Logic:**
- Creates InventoryMovement record
- Updates InventoryItem.quantityOnHand
- Uses idempotencyKey to prevent duplicate movements

**Returns:** InventoryMovement object

---

#### `inventory_movements_list`
Lists all inventory movements (audit trail).

**Parameters:**
```typescript
{
  productId?: string;
  warehouseId?: string;
  type?: string;
  limit?: number;
  offset?: number;
}
```

**Returns:** InventoryMovement[] with full audit trail

---

### 7. REPORTING (2 tools)

#### `report_gstr1_generate`
Generates GSTR-1 report (GST return document).

**Parameters:**
```typescript
{
  month: number;      // 1-12
  year: number;       // e.g., 2026
}
```

**Business Logic:**
- Fetches all invoices for the month where status = PAID or PARTIALLY_PAID
- Calculates IGST, CGST+SGST grouped by customer state
- Formats per GSTR-1 specification

**Returns:**
```typescript
{
  period: string;
  totalInvoices: number;
  totalAmount: Decimal;
  byState: Array<{
    stateCode: string;
    cgst: Decimal;
    sgst: Decimal;
    igst: Decimal;
    invoices: Array<{
      invoiceNumber: string;
      invoiceDate: DateTime;
      customerGstin?: string;
      amount: Decimal;
      igst: Decimal;
      cgst: Decimal;
      sgst: Decimal;
    }>;
  }>;
}
```

---

#### `report_activity_log_list`
Lists activity logs (audit trail) for compliance.

**Parameters:**
```typescript
{
  entity?: string;              // "Invoice", "Payment", "Customer", etc.
  action?: string;              // "CREATED", "UPDATED", "DELETED", etc.
  entityId?: string;
  startDate?: string;           // ISO datetime
  endDate?: string;
  limit?: number;
  offset?: number;
}
```

**Returns:**
```typescript
{
  logs: ActivityLog[],
  total: number
}
```

---

### 8. COMMUNICATIONS (2 tools)

#### `invoice_send_email`
Sends invoice via email to customer.

**Parameters:**
```typescript
{
  invoiceId: string;
  recipientEmail?: string;       // Override customer email
  subject?: string;              // Custom subject
  message?: string;              // Custom message
}
```

**Business Logic:**
- Fetches EmailConfig for organization
- Renders invoice PDF
- Sends via configured email provider (or nodemailer)
- Updates invoice status to SENT
- Creates activity log

**Rate Limiting:** 10/15min per org

**Returns:**
```typescript
{
  success: true;
  messageId: string;
  sentTo: string;
}
```

---

#### `invoice_send_whatsapp`
Sends invoice via WhatsApp to customer.

**Parameters:**
```typescript
{
  invoiceId: string;
  recipientPhone?: string;       // Override customer phone
  message?: string;              // Custom message
}
```

**Business Logic:**
- Fetches WhatsAppConfig for organization
- Generates short payment link if payment gateway configured
- Sends via Twilio or similar WhatsApp provider
- Creates activity log

**Rate Limiting:** 10/15min per org (shared with email)

**Returns:**
```typescript
{
  success: true;
  messageId: string;
  sentTo: string;
}
```

---

### 9. STORAGE (1 tool)

#### `storage_sign_upload_url`
Generates signed URL for direct file upload to Google Cloud Storage.

**Parameters:**
```typescript
{
  filename: string;
  contentType: string;           // "image/png", "application/pdf", etc.
  expiresInHours?: number;       // default: 1
}
```

**Business Logic:**
- Generates GCP signed URL valid for specified duration
- Restricts uploads to org's folder: `gs://bucket/org-{orgId}/`
- Tracks upload metadata

**Returns:**
```typescript
{
  uploadUrl: string;             // POST file here
  fileUrl: string;               // GET file here (public or signed)
  expiresAt: DateTime;
}
```

---

### 10. SYSTEM (2 tools)

#### `system_health_check`
Health check endpoint for monitoring.

**Returns:**
```typescript
{
  status: "ok" | "degraded" | "down";
  timestamp: DateTime;
  checks: {
    database: "ok" | "error";
    redis: "ok" | "error" | "skipped";
    email: "ok" | "error" | "skipped";
  };
}
```

---

#### `cron_process_recurring_invoices`
Processes all due recurring invoices (cron job, requires CRON_SECRET).

**Parameters:**
```typescript
{
  authorization: string;  // Bearer token = process.env.CRON_SECRET
}
```

**Business Logic:**
1. Fetches all active recurring invoices where nextIssueDate <= today
2. For each due recurring:
   - Inside transaction:
     a. Advances nextIssueDate using interval
     b. Deactivates if new nextIssueDate > endDate
     c. Generates next invoice number
     d. Creates Invoice with all items from RecurringInvoiceItems
   - Calls `invoice_send_email` if autoSend is true
   - Creates activity log

**Returns:**
```typescript
{
  processed: number;
  generated: Array<{
    invoiceId: string;
    invoiceNumber: string;
    nextIssueDate: DateTime;
  }>;
  errors: Array<{
    recurringId: string;
    error: string;
  }>;
}
```

---

## Data Resources

MCP exposes data models as resources for querying and subscriptions.

### Resource Types

#### 1. `invoice`
Single invoice by ID or query.

**Queryable Fields:**
- `id`
- `invoiceNumber`
- `status`
- `customerId`
- `organizationId`
- `issueDate`
- `dueDate`
- `createdAt`

**Returns:** Full Invoice with nested customer, items, payments

---

#### 2. `customer`
Single customer by ID.

**Returns:** Customer with organization context

---

#### 3. `recurring_invoice`
Single recurring schedule by ID.

**Returns:** RecurringInvoice with items, customer, and generated invoices

---

#### 4. `product`
Single product by ID.

**Returns:** Product with category, inventory levels across warehouses

---

#### 5. `activity_log`
Query audit log entries.

**Queryable:**
- `entityId`
- `entity`
- `action`
- `organizationId`
- Date range

---

## Feature Categories

### Feature 1: Invoice Lifecycle

**Workflow:**
```
1. Create (DRAFT)
   ↓
2. Send to Customer (→ SENT)
   ↓
3a. Full Payment → PAID
3b. Partial Payment → PARTIALLY_PAID → (more payments) → PAID
3c. No Payment + Past Due Date → OVERDUE
   ↓
4. Terminal: PAID or CANCELLED
```

**MCP Tools Involved:**
- `invoice_create`
- `invoice_change_status`
- `invoice_send_email`
- `invoice_send_whatsapp`
- `payment_record`
- `payment_link_create`

**Example Flow (Claude automation):**
```
Claude Agent → invoice_create
  ↓ (auto)
  → invoice_send_email
  ↓ (wait for payment)
  → payment_webhook_process (Razorpay calls this)
  ↓ (auto)
  → invoice_change_status to PAID
  ↓ (log)
  → report_activity_log_list
```

---

### Feature 2: Recurring Billing

**Workflow:**
```
1. Create Recurring Schedule (WEEKLY/MONTHLY/etc.)
   ↓
2. Cron runs daily at 20:30 UTC (02:00 IST)
   ↓
3. For each due schedule:
   - Generate Invoice from template
   - Optional: Auto-email to customer
   ↓
4. Advance nextIssueDate for next cycle
   ↓
5. Deactivate if past endDate
```

**MCP Tools:**
- `recurring_create`
- `recurring_update`
- `recurring_toggle_active`
- `recurring_manual_run` (for testing)
- `cron_process_recurring_invoices` (Vercel cron handler)

**Example:** SaaS company with monthly billing
```json
{
  "customerId": "customer-123",
  "title": "Monthly SaaS Subscription",
  "interval": "MONTHLY",
  "nextIssueDate": "2026-06-01T00:00:00Z",
  "endDate": "2027-05-31T23:59:59Z",
  "dueDays": 15,
  "autoSend": true,
  "items": [
    {
      "description": "SaaS Premium Plan",
      "quantity": 1,
      "unitPrice": 5000,
      "taxRate": 18
    }
  ]
}
```

---

### Feature 3: GST Compliance

**Automatic Calculation:**
- **Intra-state:** CGST (half of rate) + SGST (half of rate)
- **Inter-state:** IGST (full rate)

**Determination:**
```typescript
isInterState = organization.stateCode !== customer.stateCode
```

**Example:**
```
Organization: MH (Maharashtra)
Customer: KA (Karnataka)
Item: ₹1000 @ 18% tax

Result:
- isInterState = true
- IGST = ₹180 (18% of ₹1000)
- Total = ₹1180
```

---

### Feature 4: Inventory Tracking

**Automatic Deductions:**
When invoice is paid:
1. For each InvoiceItem with productId:
2. Create InventoryMovement (type: SALE)
3. Deduct from InventoryItem.quantityOnHand

**Idempotency:**
Uses `idempotencyKey` = `sale-paid:{invoiceId}:{invoiceItemId}` to prevent duplicate deductions

**Reorder Logic:**
Can flag items where `quantityOnHand < reorderPoint` for procurement

---

### Feature 5: Payment Processing

**Razorpay Integration:**
```
1. Generate Payment Link (POST /api/invoices/[id]/payment-link)
   ↓
2. Share with customer (Email, WhatsApp, SMS)
   ↓
3. Customer pays via link
   ↓
4. Razorpay sends webhook to POST /api/webhooks/razorpay
   ↓
5. System:
   - Verifies HMAC signature
   - Creates Payment record
   - Updates Invoice status
   - Deducts inventory
   - Logs activity
```

---

### Feature 6: Reporting & Compliance

**GSTR-1 Generation:**
- Monthly report of GST collected
- Grouped by customer state
- Includes CGST, SGST, IGST breakdown

**Activity Audit Trail:**
- Every create/update/delete logged
- Searchable by entity, action, date range
- For compliance audits

---

## Implementation Guide

### Step 1: Set Up MCP Server Project

```bash
# Create new Node.js project
mkdir invoicely-mcp-server
cd invoicely-mcp-server
npm init -y

# Install dependencies
npm install @anthropic-ai/sdk dotenv zod prisma
npm install -D @types/node typescript ts-node
```

### Step 2: Implement Tools

Create `src/tools/` directory with one file per tool category:

```
src/
├── tools/
│   ├── invoices.ts        (6 tools: list, create, get, update, delete, change_status)
│   ├── customers.ts       (3 tools: list, create, update)
│   ├── payments.ts        (4 tools: record, create_link, config, webhook)
│   ├── recurring.ts       (5 tools: list, create, get, update, toggle, manual_run)
│   ├── products.ts        (3 tools: list, create, update)
│   ├── inventory.ts       (4 tools: warehouse_list, stock_get, movement_record, movements_list)
│   ├── reports.ts         (2 tools: gstr1_generate, activity_log_list)
│   ├── communications.ts  (2 tools: send_email, send_whatsapp)
│   ├── storage.ts         (1 tool: sign_upload_url)
│   └── system.ts          (2 tools: health_check, cron_process_recurring)
├── resources.ts           (Invoice, Customer, Product resources)
├── mcp-server.ts          (Main MCP server implementation)
├── config.ts              (Auth, environment variables)
└── utils.ts               (Helpers, error handling)
```

### Step 3: Create MCP Server Handler

```typescript
// src/mcp-server.ts
import Anthropic from "@anthropic-ai/sdk";

const client = new Anthropic();

async function handleMcpRequest(request: McpRequest) {
  const { method, path, body } = request;

  if (method === "GET" && path === "/mcp/tools") {
    // Return all available tools
    return listTools();
  }

  if (method === "POST" && path.startsWith("/mcp/tools/")) {
    // Invoke a tool
    const toolName = path.split("/").pop();
    return invokeTool(toolName, body);
  }

  if (method === "GET" && path.startsWith("/mcp/resources/")) {
    // Query a resource
    const resourcePath = path.split("/").slice(3).join("/");
    return queryResource(resourcePath);
  }

  return { error: "Not found", status: 404 };
}

async function listTools() {
  return {
    tools: [
      {
        name: "invoice_list",
        description: "List all invoices for the organization",
        inputSchema: {
          type: "object",
          properties: {
            status: { type: "string" },
            limit: { type: "number" },
          },
        },
      },
      // ... more tools
    ],
  };
}

async function invokeTool(
  name: string,
  params: Record<string, unknown>
) {
  switch (name) {
    case "invoice_list":
      return invoiceList(params);
    case "invoice_create":
      return invoiceCreate(params);
    // ... more cases
    default:
      return { error: `Unknown tool: ${name}`, status: 400 };
  }
}
```

### Step 4: Implement Tool Handlers

```typescript
// src/tools/invoices.ts
import { prisma } from "@invoicely-api";

export async function invoiceList(params: {
  status?: string;
  limit?: number;
  offset?: number;
}) {
  const { status, limit = 50, offset = 0 } = params;

  const invoices = await prisma.invoice.findMany({
    where: {
      organizationId: getCurrentOrgId(),
      ...(status && { status }),
    },
    take: limit,
    skip: offset,
    include: { customer: true, items: true },
  });

  return {
    invoices,
    total: await countInvoices(),
    hasMore: offset + limit < await countInvoices(),
  };
}

export async function invoiceCreate(params: InvoiceCreateInput) {
  // Validation
  const validation = validateInvoiceInput(params);
  if (!validation.success) {
    throw new Error(`Validation failed: ${validation.error}`);
  }

  // Business logic (GST calculation, inventory, etc.)
  const invoice = await createInvoiceWithDependencies(params);

  return invoice;
}
```

### Step 5: Add Authentication Middleware

```typescript
// src/config.ts
import { Router } from "express";

export function authMiddleware(req, res, next) {
  const auth = req.headers.authorization;
  if (!auth?.startsWith("Bearer ")) {
    return res.status(401).json({ error: "Unauthorized" });
  }

  const token = auth.slice(7);
  const userId = verifyJWT(token); // Verify with your auth provider

  if (!userId) {
    return res.status(401).json({ error: "Invalid token" });
  }

  req.userId = userId;
  next();
}
```

### Step 6: Deploy MCP Server

```bash
# Option A: Deploy to Vercel
npm install -g vercel
vercel deploy

# Option B: Deploy to Railway
npm install -g railway
railway deploy

# Option C: Self-hosted
docker build -t invoicely-mcp .
docker run -p 3001:3001 invoicely-mcp
```

### Step 7: Register with Claude

```typescript
// In Claude's system prompt or config
const mcpServers = [
  {
    name: "invoicely",
    url: "https://invoicely-mcp.example.com",
    auth: {
      type: "Bearer",
      token: process.env.INVOICELY_MCP_TOKEN,
    },
  },
];
```

---

## Usage Examples

### Example 1: Create Invoice and Send Email

**Claude Prompt:**
> "Create an invoice for customer 'Acme Corp' with 2 items: 'Consulting Services' for ₹50,000 (18% tax) and 'Travel Expenses' for ₹5,000 (0% tax). Set due date to 30 days from now and send via email."

**Claude Actions:**
```javascript
// 1. Create invoice
const invoice = await mcp.invoke("invoice_create", {
  invoiceNumber: "INV-001",
  issueDate: "2026-05-07T00:00:00Z",
  dueDate: "2026-06-07T00:00:00Z",
  customerNameOrId: "Acme Corp",
  items: [
    {
      description: "Consulting Services",
      quantity: 1,
      unitPrice: 50000,
      taxRate: 18,
    },
    {
      description: "Travel Expenses",
      quantity: 1,
      unitPrice: 5000,
      taxRate: 0,
    },
  ],
});

// 2. Send email
await mcp.invoke("invoice_send_email", {
  invoiceId: invoice.id,
});

return `Invoice ${invoice.invoiceNumber} created and sent to customer. Total: ₹${invoice.total}`;
```

---

### Example 2: Set Up Recurring Monthly Billing

**Claude Prompt:**
> "Set up recurring monthly invoicing for customer 'TechStart Inc'. Charge ₹25,000 per month for 'Cloud Hosting Services' (18% tax). Start next month and auto-send invoice every month."

**Claude Actions:**
```javascript
const recurring = await mcp.invoke("recurring_create", {
  customerId: "techstart-inc-id",
  title: "Monthly Cloud Hosting",
  interval: "MONTHLY",
  nextIssueDate: "2026-06-01T00:00:00Z",
  dueDays: 30,
  autoSend: true,
  items: [
    {
      description: "Cloud Hosting Services",
      quantity: 1,
      unitPrice: 25000,
      taxRate: 18,
    },
  ],
});

return `Recurring invoice set up. First invoice will be generated on ${recurring.nextIssueDate}`;
```

---

### Example 3: Check Invoice Payment Status

**Claude Prompt:**
> "Check payment status for invoice INV-042. If partially paid, tell me how much is outstanding and offer to send a payment reminder."

**Claude Actions:**
```javascript
// 1. Find invoice by number
const invoices = await mcp.invoke("invoice_list", {
  limit: 100,
});
const invoice = invoices.invoices.find((inv) =>
  inv.invoiceNumber === "INV-042"
);

// 2. Calculate outstanding
const totalPayments = invoice.payments.reduce((sum, p) => sum + p.amount, 0);
const outstanding = invoice.total - totalPayments;

// 3. Send payment link if needed
if (outstanding > 0) {
  const link = await mcp.invoke("payment_link_create", {
    invoiceId: invoice.id,
  });

  return `Invoice ${invoice.invoiceNumber}: ₹${outstanding} outstanding. Payment link: ${link.shortUrl}`;
}

return `Invoice ${invoice.invoiceNumber} is fully paid.`;
```

---

### Example 4: Generate Monthly GST Report

**Claude Prompt:**
> "Generate the GSTR-1 report for May 2026. Show me how much GST was collected by state."

**Claude Actions:**
```javascript
const report = await mcp.invoke("report_gstr1_generate", {
  month: 5,
  year: 2026,
});

const summary = report.byState
  .map(
    (state) =>
      `${state.stateCode}: CGST ₹${state.cgst}, SGST ₹${state.sgst}, IGST ₹${state.igst}`
  )
  .join("\n");

return `GSTR-1 Report for May 2026:\n${summary}\n\nTotal: ₹${report.totalAmount}`;
```

---

### Example 5: Audit Trail Query

**Claude Prompt:**
> "Show me all payment-related activities for the last 7 days."

**Claude Actions:**
```javascript
const sevenDaysAgo = new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString();

const logs = await mcp.invoke("report_activity_log_list", {
  action: "PAYMENT",
  startDate: sevenDaysAgo,
  limit: 50,
});

const summary = logs.logs
  .map((log) => `${log.createdAt}: ${log.action} on ${log.entity} ${log.entityId}`)
  .join("\n");

return `Payment activities (last 7 days):\n${summary}`;
```

---

## Configuration

### Environment Variables

```bash
# Authentication
AUTH_SECRET=your-secret-key
AUTH_URL=https://your-auth-provider.com

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/invoicely

# Payment Gateway (Optional)
RAZORPAY_KEY_ID=your-razorpay-key
RAZORPAY_KEY_SECRET=your-razorpay-secret

# Email Configuration
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password

# WhatsApp Configuration (Optional)
WHATSAPP_PROVIDER=twilio
TWILIO_ACCOUNT_SID=your-sid
TWILIO_AUTH_TOKEN=your-token
TWILIO_PHONE_NUMBER=+1234567890

# Storage (Optional)
GCP_PROJECT_ID=your-gcp-project
GCP_BUCKET_NAME=your-bucket
GCP_SERVICE_ACCOUNT_KEY=/path/to/key.json

# Rate Limiting
UPSTASH_REDIS_REST_URL=https://your-upstash-url
UPSTASH_REDIS_REST_TOKEN=your-token

# Cron Jobs
CRON_SECRET=your-cron-secret

# MCP Server
MCP_PORT=3001
MCP_AUTH_TOKEN=your-mcp-token
```

### Docker Deployment

```dockerfile
# Dockerfile
FROM node:20-alpine

WORKDIR /app

COPY package*.json ./
RUN npm ci --only=production

COPY . .

RUN npm run build

EXPOSE 3001

CMD ["npm", "start"]
```

```yaml
# docker-compose.yml
version: "3.8"

services:
  mcp-server:
    build: .
    ports:
      - "3001:3001"
    environment:
      DATABASE_URL: ${DATABASE_URL}
      UPSTASH_REDIS_REST_URL: ${UPSTASH_REDIS_REST_URL}
      # ... other env vars
    depends_on:
      - postgres
      - redis

  postgres:
    image: postgres:15-alpine
    environment:
      POSTGRES_PASSWORD: postgres
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
```

---

## Best Practices

### 1. Idempotency

All mutations should be idempotent when possible:

```typescript
// ✅ CORRECT: Payment with idempotency key
const idempotencyKey = `payment-${invoiceId}-${attemptNumber}`;
const payment = await upsertPayment(invoiceId, amount, {
  idempotencyKey,
});

// ✅ CORRECT: Inventory movement with idempotency
const idempotencyKey = `sale-paid:${invoiceId}:${invoiceItemId}`;
const movement = await createInventoryMovement({
  idempotencyKey,
  quantity: -item.quantity,
});
```

### 2. Transaction Safety

Use database transactions for multi-step operations:

```typescript
// ✅ CORRECT: Atomic invoice creation
const invoice = await prisma.$transaction(async (tx) => {
  const inv = await tx.invoice.create({
    data: { /* ... */ },
  });

  if (inventoryEnabled) {
    await tx.inventoryMovement.create({
      data: { invoiceId: inv.id, /* ... */ },
    });
  }

  await tx.activityLog.create({
    data: { entityId: inv.id, action: "CREATED" },
  });

  return inv;
});
```

### 3. Error Handling

Provide clear, actionable error messages:

```typescript
// ✅ GOOD: Specific, actionable error
{
  error: "Invoice INV-042 is already paid. Cannot create another payment link.",
  code: "INVOICE_ALREADY_PAID",
  suggestion: "Try a different invoice or check payment history."
}

// ❌ BAD: Vague or technical error
{
  error: "An error occurred"
}

// ❌ BAD: Exposing internal details
{
  error: "Unique constraint failed on `Invoice_organizationId_invoiceNumber_key`"
}
```

### 4. Logging Context

Always include relevant context in logs:

```typescript
// ✅ CORRECT
console.log("[POST /api/invoices]", {
  invoiceId: invoice.id,
  organizationId: orgId,
  customerId: customer.id,
  action: "CREATED",
  total: invoice.total,
  timestamp: new Date().toISOString(),
});

// ❌ INSUFFICIENT
console.log("Invoice created");
```

### 5. Rate Limiting Strategy

Apply rate limits to sensitive operations:

```typescript
// ✅ CORRECT: Rate limit by organization
const rateLimit = await checkAuthRateLimit(`payment:${organizationId}`);

// ❌ WRONG: Rate limit by IP (affects multi-tenant systems)
const rateLimit = await checkAuthRateLimit(`payment:${clientIp}`);
```

### 6. Decimal Precision

Handle currency carefully:

```typescript
// ✅ CORRECT: Store as Decimal, compare with tolerance
const TOLERANCE = 0.01; // ₹0.01
if (amount > outstanding + TOLERANCE) {
  throw new Error("Overpayment");
}

// ❌ WRONG: JavaScript floats lose precision
const remaining = total - paid; // 100.30 - 50.10 = 50.199999999
```

### 7. Org Isolation

**Every** database query must include organizationId:

```typescript
// ✅ CORRECT: Org isolation enforced
const invoice = await prisma.invoice.findUnique({
  where: {
    id: invoiceId,
    organizationId: currentOrgId, // CRITICAL!
  },
});

// ❌ DANGEROUS: Org isolation bypassed
const invoice = await prisma.invoice.findUnique({
  where: { id: invoiceId }, // User A can access User B's data!
});
```

### 8. Validation Before Mutation

Always validate before creating/updating:

```typescript
// ✅ CORRECT: Validation before mutation
const validation = validateInvoiceInput(body);
if (!validation.success) {
  return { error: validation.error, status: 400 };
}

// Only proceed after validation passes
const invoice = await createInvoice(validation.data);

// ❌ WRONG: Validation after mutation
const invoice = await createInvoice(body);
if (!validateInvoiceOutput(invoice)) {
  await deleteInvoice(invoice.id); // Cleanup required!
}
```

### 9. Audit Trail Completeness

Log all critical operations:

```typescript
// ✅ Log successful operations
await logApiAction(orgId, "Invoice", invoiceId, "PAYMENT_RECORDED", {
  amount,
  method,
  newStatus: invoice.status,
});

// ✅ Log failed operations
await logApiAction(orgId, "Invoice", invoiceId, "PAYMENT_FAILED", {
  amount,
  reason: error.message,
});
```

### 10. Type Safety

No `as any` casts in production:

```typescript
// ✅ CORRECT: Type-safe
interface RazorpayResponse {
  id: string;
  short_url: string;
}

const response = (await razorpay.paymentLink.create(
  config
)) as RazorpayResponse;

// ❌ WRONG: Type-unsafe
const response = (await razorpay.paymentLink.create(config)) as any;
```

---

## Summary

This MCP documentation provides a complete specification for building an MCP server that exposes all of Invoicely's capabilities. The implementation enables:

✅ **Claude Integration**: AI-powered invoice management and automation  
✅ **Third-party Automation**: Workflows via standardized MCP protocol  
✅ **Multi-tenant Safety**: Strict org isolation on all operations  
✅ **Production-Ready**: Error handling, validation, logging, rate limiting  
✅ **Compliance**: Full audit trails for financial operations  
✅ **GST Compliance**: Automatic GST calculations per Indian regulations  
✅ **Payment Integration**: Razorpay webhooks and payment flows  
✅ **Extensible**: Easy to add new tools and resources  

**Next Steps:**
1. Review and approve this specification
2. Implement MCP server using provided templates
3. Deploy to staging environment
4. Test all tools with Claude
5. Deploy to production
6. Monitor via activity logs and health checks

---

*Document Generated: May 7, 2026  
For questions or updates, refer to the main codebase at: https://github.com/Agility-AI-Pvt-Ltd/invoice*
