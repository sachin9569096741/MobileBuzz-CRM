import os, secrets
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from pydantic_settings import BaseSettings
from sqlalchemy import create_engine, String, Integer, Float, Text, ForeignKey, DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from jose import jwt, JWTError
from passlib.context import CryptContext

class Settings(BaseSettings):
    DATABASE_URL:str="sqlite:///./mobilebuzz.db"
    SECRET_KEY:str="replace-this-secret"
    ACCESS_TOKEN_EXPIRE_MINUTES:int=720
    CORS_ORIGINS:str="http://localhost:5174,https://mobilebuzz-eight.vercel.app"
    SEED_ADMIN:bool=True
    class Config: env_file=".env"
s=Settings()
engine=create_engine(s.DATABASE_URL,connect_args={"check_same_thread":False} if s.DATABASE_URL.startswith("sqlite") else {},pool_pre_ping=True)
SessionLocal=sessionmaker(bind=engine,autoflush=False)
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__="users"
    id:Mapped[int]=mapped_column(primary_key=True)
    name:Mapped[str]=mapped_column(String(120))
    email:Mapped[str]=mapped_column(String(255),unique=True,index=True)
    password_hash:Mapped[str]=mapped_column(String(255))
    role:Mapped[str]=mapped_column(String(30),default="staff")
class Lead(Base):
    __tablename__="leads"
    id:Mapped[int]=mapped_column(primary_key=True)
    name:Mapped[str]=mapped_column(String(150)); phone:Mapped[str]=mapped_column(String(30),index=True)
    email:Mapped[str|None]=mapped_column(String(255),nullable=True)
    brand:Mapped[str|None]=mapped_column(String(80),nullable=True); model:Mapped[str|None]=mapped_column(String(120),nullable=True)
    issue:Mapped[str|None]=mapped_column(Text,nullable=True); source:Mapped[str]=mapped_column(String(50),default="website")
    campaign:Mapped[str|None]=mapped_column(String(150),nullable=True); utm_source:Mapped[str|None]=mapped_column(String(120),nullable=True)
    utm_medium:Mapped[str|None]=mapped_column(String(120),nullable=True); utm_campaign:Mapped[str|None]=mapped_column(String(150),nullable=True)
    status:Mapped[str]=mapped_column(String(40),default="new"); notes:Mapped[str|None]=mapped_column(Text,nullable=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
class Customer(Base):
    __tablename__="customers"
    id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(150))
    phone:Mapped[str]=mapped_column(String(30),index=True); email:Mapped[str|None]=mapped_column(String(255),nullable=True)
    address:Mapped[str|None]=mapped_column(Text,nullable=True)
class Repair(Base):
    __tablename__="repairs"
    id:Mapped[int]=mapped_column(primary_key=True); order_no:Mapped[str]=mapped_column(String(40),unique=True)
    customer_id:Mapped[int]=mapped_column(ForeignKey("customers.id")); brand:Mapped[str]=mapped_column(String(80))
    model:Mapped[str]=mapped_column(String(120)); issue:Mapped[str]=mapped_column(Text); service:Mapped[str]=mapped_column(String(100))
    status:Mapped[str]=mapped_column(String(40),default="booked"); technician:Mapped[str|None]=mapped_column(String(120),nullable=True)
    estimate:Mapped[float]=mapped_column(Float,default=0); final_amount:Mapped[float]=mapped_column(Float,default=0)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),server_default=func.now())
class Task(Base):
    __tablename__="tasks"
    id:Mapped[int]=mapped_column(primary_key=True); title:Mapped[str]=mapped_column(String(200))
    description:Mapped[str|None]=mapped_column(Text,nullable=True); status:Mapped[str]=mapped_column(String(30),default="open")
    priority:Mapped[str]=mapped_column(String(20),default="normal")
class Appointment(Base):
    __tablename__="appointments"
    id:Mapped[int]=mapped_column(primary_key=True); customer_name:Mapped[str]=mapped_column(String(150))
    phone:Mapped[str]=mapped_column(String(30)); service:Mapped[str]=mapped_column(String(120))
    address:Mapped[str|None]=mapped_column(Text,nullable=True); scheduled_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True)
    status:Mapped[str]=mapped_column(String(30),default="scheduled")
class Payment(Base):
    __tablename__="payments"
    id:Mapped[int]=mapped_column(primary_key=True); repair_id:Mapped[int]=mapped_column(ForeignKey("repairs.id"))
    amount:Mapped[float]=mapped_column(Float); method:Mapped[str]=mapped_column(String(30),default="cash")
    status:Mapped[str]=mapped_column(String(30),default="paid"); reference:Mapped[str|None]=mapped_column(String(120),nullable=True)



class Complaint(Base):
    __tablename__ = "complaints"

    id: Mapped[int] = mapped_column(primary_key=True)
    complaint_no: Mapped[str] = mapped_column(
        String(40), unique=True, index=True
    )
    customer_name: Mapped[str] = mapped_column(String(150))
    phone: Mapped[str] = mapped_column(String(30), index=True)
    email: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    category: Mapped[str] = mapped_column(String(100))
    repair_order_no: Mapped[str | None] = mapped_column(
        String(40), nullable=True
    )
    description: Mapped[str] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(
        String(20), default="medium"
    )
    status: Mapped[str] = mapped_column(
        String(30), default="open"
    )
    assigned_to: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    internal_notes: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    resolution: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

Base.metadata.create_all(engine)
app=FastAPI(title="MobileBuzz CRM API",version="1.0.0")
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in s.CORS_ORIGINS.split(",")],allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
pwd=CryptContext(schemes=["bcrypt"],deprecated="auto"); bearer=HTTPBearer(auto_error=False)
def dbdep():
    db=SessionLocal()
    try: yield db
    finally: db.close()
def token_for(u):
    exp=datetime.now(timezone.utc)+timedelta(minutes=s.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub":str(u.id),"role":u.role,"exp":exp},s.SECRET_KEY,algorithm="HS256")
def auth(c:HTTPAuthorizationCredentials=Depends(bearer),db:Session=Depends(dbdep)):
    if not c: raise HTTPException(401,"Login required")
    try: uid=int(jwt.decode(c.credentials,s.SECRET_KEY,algorithms=["HS256"])["sub"])
    except (JWTError,ValueError,KeyError): raise HTTPException(401,"Invalid or expired token")
    u=db.get(User,uid)
    if not u: raise HTTPException(401,"User unavailable")
    return u
def admin(u=Depends(auth)):
    if u.role not in ("admin","manager"): raise HTTPException(403,"Manager permission required")
    return u
class Login(BaseModel): email:EmailStr; password:str
class LeadIn(BaseModel):
    name:str; phone:str; email:EmailStr|None=None; brand:str|None=None; model:str|None=None
    issue:str|None=None; source:str="website"; campaign:str|None=None; utm_source:str|None=None
    utm_medium:str|None=None; utm_campaign:str|None=None; status:str="new"; notes:str|None=None
@app.on_event("startup")
def seed():
    if s.SEED_ADMIN:
        d=SessionLocal()
        try:
            if not d.query(User).filter_by(email="admin@mobilebuzz.in").first():
                d.add(User(name="MobileBuzz Admin",email="admin@mobilebuzz.in",password_hash=pwd.hash("ChangeMe123!"),role="admin"));d.commit()
        finally:d.close()
@app.get("/api/health")
def health(): return {"status":"ok","name":"MobileBuzz CRM API"}
@app.post("/api/auth/login")
def login(x:Login,d:Session=Depends(dbdep)):
    u=d.query(User).filter(func.lower(User.email)==x.email.lower()).first()
    if not u or not pwd.verify(x.password,u.password_hash): raise HTTPException(401,"Incorrect email or password")
    return {"access_token":token_for(u),"token_type":"bearer","user":{"id":u.id,"name":u.name,"email":u.email,"role":u.role}}
@app.get("/api/auth/me")
def me(u=Depends(auth)): return {"id":u.id,"name":u.name,"email":u.email,"role":u.role}
@app.post("/api/users")
def add_user(x:dict,d:Session=Depends(dbdep),u=Depends(admin)):
    if not all(x.get(k) for k in ("name","email","password")): raise HTTPException(422,"name, email and password required")
    if d.query(User).filter_by(email=x["email"].lower()).first(): raise HTTPException(409,"Email already exists")
    row=User(name=x["name"],email=x["email"].lower(),password_hash=pwd.hash(x["password"]),role=x.get("role","staff"));d.add(row);d.commit();return {"id":row.id,"name":row.name,"email":row.email,"role":row.role}
@app.get("/api/users")
def users(d:Session=Depends(dbdep),u=Depends(admin)): return [{"id":x.id,"name":x.name,"email":x.email,"role":x.role} for x in d.query(User).all()]
@app.post("/api/leads/public")
def public_lead(x:LeadIn,d:Session=Depends(dbdep)):
    row=Lead(**x.model_dump());d.add(row);d.commit();d.refresh(row);return row
@app.get("/api/leads")
def leads(search:str|None=None,status:str|None=None,source:str|None=None,d:Session=Depends(dbdep),u=Depends(auth)):
    q=d.query(Lead)
    if search:q=q.filter((Lead.name.ilike(f"%{search}%"))|(Lead.phone.ilike(f"%{search}%"))|(Lead.model.ilike(f"%{search}%")))
    if status:q=q.filter(Lead.status==status)
    if source:q=q.filter(Lead.source==source)
    return q.order_by(Lead.id.desc()).limit(500).all()
@app.patch("/api/leads/{lid}")
def patch_lead(lid:int,x:dict,d:Session=Depends(dbdep),u=Depends(auth)):

    row=d.get(Lead,lid)
    if not row:raise HTTPException(404,"Lead not found")
    for k,v in x.items():
        if k in {"name","phone","email","brand","model","issue","source","campaign","status","notes"}:setattr(row,k,v)
    d.commit();d.refresh(row);return row


class ComplaintIn(BaseModel):
    customer_name: str
    phone: str
    email: EmailStr | None = None
    category: str
    repair_order_no: str | None = None
    description: str


@app.post("/api/complaints/public")
def create_public_complaint(
    x: ComplaintIn,
    d: Session = Depends(dbdep)
):
    if not x.customer_name.strip() or not x.phone.strip():
        raise HTTPException(422, "Name and phone are required")

    if not x.description.strip():
        raise HTTPException(422, "Complaint description required")

    allowed_categories = {
        "repair quality issue",
        "technician behaviour",
        "delayed repair",
        "pricing or payment dispute",
        "device damage during repair",
        "warranty-related complaint",
        "pickup and delivery issue",
        "other"
    }

    if x.category.lower() not in allowed_categories:
        raise HTTPException(422, "Invalid complaint category")

    complaint_no = (
        f"CMP-{datetime.now(timezone.utc):%Y%m%d}-"
        f"{secrets.token_hex(3).upper()}"
    )

    row = Complaint(
        complaint_no=complaint_no,
        customer_name=x.customer_name.strip(),
        phone=x.phone.strip(),
        email=x.email,
        category=x.category,
        repair_order_no=x.repair_order_no,
        description=x.description.strip(),
        priority="medium",
        status="open"
    )

    try:
        d.add(row)
        d.commit()
        d.refresh(row)

        return {
            "message": "Complaint registered successfully",
            "complaint_no": row.complaint_no,
            "status": row.status
        }

    except Exception:
        d.rollback()
        raise

@app.get("/api/complaints")
def get_complaints(
    d: Session = Depends(dbdep),
    u=Depends(admin)
):
    return (
        d.query(Complaint)
        .order_by(Complaint.id.desc())
        .limit(500)
        .all()
    )


@app.patch("/api/complaints/{complaint_id}")
def update_complaint(
    complaint_id: int,
    x: dict,
    d: Session = Depends(dbdep),
    u=Depends(admin)
):
    row = d.get(Complaint, complaint_id)

    if not row:
        raise HTTPException(404, "Complaint not found")

    allowed = {
        "priority": {"low", "medium", "high", "critical"},
        "status": {
            "open", "under_review", "in_progress",
            "resolved", "rejected"
        }
    }

    for field, values in allowed.items():
        if field in x:
            value = str(x[field]).lower()
            if value not in values:
                raise HTTPException(422, f"Invalid {field}")
            setattr(row, field, value)

    if "assigned_to" in x:
        row.assigned_to = x["assigned_to"]

    if "internal_notes" in x:
        row.internal_notes = x["internal_notes"]

    if "resolution" in x:
        row.resolution = x["resolution"]

    d.commit()
    d.refresh(row)

    return row

@app.post("/api/leads/{lid}/convert")
def convert_lead_to_customer(
    lid: int,
    d: Session = Depends(dbdep),
    u=Depends(auth)
):
    lead = d.get(Lead, lid)

    if not lead:
        raise HTTPException(404, "Lead not found")

    # Prevent duplicate conversion
    if lead.status == "converted":
        customer = d.query(Customer).filter(
            Customer.phone == lead.phone
        ).first()

        if customer:
            return {
                "message": "Lead already converted",
                "lead_id": lead.id,
                "customer_id": customer.id
            }

    # Reuse customer if phone already exists
    customer = d.query(Customer).filter(
        Customer.phone == lead.phone
    ).first()

    try:
        if not customer:
            customer = Customer(
                name=lead.name,
                phone=lead.phone,
                email=lead.email
            )
            d.add(customer)
            d.flush()

        lead.status = "converted"
        d.commit()
        d.refresh(customer)

        return {
            "message": "Lead converted successfully",
            "lead_id": lead.id,
            "customer": {
                "id": customer.id,
                "name": customer.name,
                "phone": customer.phone,
                "email": customer.email
            }
        }

    except Exception:
        d.rollback()
        raise

@app.get("/api/customers")
def customers(d:Session=Depends(dbdep),u=Depends(auth)):return d.query(Customer).order_by(Customer.id.desc()).limit(500).all()
@app.post("/api/customers")
def add_customer(x:dict,d:Session=Depends(dbdep),u=Depends(auth)):
    if not x.get("name") or not x.get("phone"):raise HTTPException(422,"Name and phone required")
    row=Customer(**{k:v for k,v in x.items() if k in {"name","phone","email","address"}});d.add(row);d.commit();d.refresh(row);return row
@app.get("/api/repairs")
def repairs(d:Session=Depends(dbdep),u=Depends(auth)):return d.query(Repair).order_by(Repair.id.desc()).all()
@app.post("/api/repairs")
def add_repair(x:dict,d:Session=Depends(dbdep),u=Depends(auth)):
    if not d.get(Customer,x.get("customer_id")):raise HTTPException(404,"Customer not found")
    row=Repair(order_no="MB-"+secrets.token_hex(4).upper(),**{k:v for k,v in x.items() if k in {"customer_id","brand","model","issue","service","status","technician","estimate","final_amount"}})
    d.add(row);d.commit();d.refresh(row);return row
@app.patch("/api/repairs/{rid}")
def patch_repair(rid:int,x:dict,d:Session=Depends(dbdep),u=Depends(auth)):
    row=d.get(Repair,rid)
    if not row:raise HTTPException(404,"Repair not found")
    for k,v in x.items():
        if k in {"status","technician","estimate","final_amount"}:setattr(row,k,v)
    d.commit();return {"id":row.id,"status":row.status}
@app.get("/api/tasks")
def tasks(d:Session=Depends(dbdep),u=Depends(auth)):return d.query(Task).order_by(Task.id.desc()).all()
@app.post("/api/tasks")
def add_task(x:dict,d:Session=Depends(dbdep),u=Depends(auth)):
    row=Task(title=x.get("title",""),description=x.get("description"),priority=x.get("priority","normal"));d.add(row);d.commit();d.refresh(row);return row
@app.patch("/api/tasks/{tid}")
def patch_task(tid:int,x:dict,d:Session=Depends(dbdep),u=Depends(auth)):
    row=d.get(Task,tid)
    if not row:raise HTTPException(404,"Task not found")
    for k,v in x.items():
        if k in {"title","description","status","priority"}:setattr(row,k,v)
    d.commit();d.refresh(row);return row
@app.get("/api/appointments")
def appointments(d:Session=Depends(dbdep),u=Depends(auth)):return d.query(Appointment).order_by(Appointment.id.desc()).all()
@app.post("/api/appointments")
def add_appointment(x:dict,d:Session=Depends(dbdep),u=Depends(auth)):
    row=Appointment(customer_name=x.get("customer_name",""),phone=x.get("phone",""),service=x.get("service",""),address=x.get("address"),status=x.get("status","scheduled"));d.add(row);d.commit();d.refresh(row);return row
@app.get("/api/payments")
def payments(d:Session=Depends(dbdep),u=Depends(auth)):return d.query(Payment).order_by(Payment.id.desc()).all()
@app.post("/api/payments")
def add_payment(x:dict,d:Session=Depends(dbdep),u=Depends(auth)):
    if not d.get(Repair,x.get("repair_id")):raise HTTPException(404,"Repair order not found")
    row=Payment(repair_id=x["repair_id"],amount=x["amount"],method=x.get("method","cash"),status=x.get("status","paid"),reference=x.get("reference"));d.add(row);d.commit();d.refresh(row);return row
@app.get("/api/dashboard")
def dashboard(d:Session=Depends(dbdep),u=Depends(auth)):
    sources=d.query(Lead.source,func.count(Lead.id)).group_by(Lead.source).all()
    return {"leads":d.query(Lead).count(),"new_leads":d.query(Lead).filter_by(status="new").count(),"customers":d.query(Customer).count(),"active_repairs":d.query(Repair).filter(Repair.status.notin_(["completed","cancelled"])).count(),"revenue":float(d.query(func.coalesce(func.sum(Payment.amount),0)).filter_by(status="paid").scalar() or 0),"lead_sources":[{"source":a,"count":b} for a,b in sources]}
