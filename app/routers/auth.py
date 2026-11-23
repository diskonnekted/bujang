from fastapi import APIRouter, HTTPException, Depends, status
from app.database import get_db
from app.models import UserRegister, UserLogin, TokenResponse, UserResponse
from app.auth import hash_password, verify_password, create_access_token, get_current_user
from typing import Dict, Any

router = APIRouter(prefix="/api/auth", tags=["Authentication (Autentikasi Pengguna)"])

@router.post("/register", response_model=TokenResponse, status_code=201)
def register(user_data: UserRegister):
    """Pendaftaran akun privat baru untuk aplikasi Bujang."""
    email_clean = user_data.email.strip().lower()
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE email = ?", (email_clean,))
        if cursor.fetchone():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email sudah terdaftar. Silakan gunakan email lain atau login."
            )
            
        hashed_pwd = hash_password(user_data.password)
        cursor.execute("""
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?)
        """, (user_data.name.strip(), email_clean, hashed_pwd))
        new_id = cursor.lastrowid
        
        cursor.execute("SELECT id, name, email, created_at FROM users WHERE id = ?", (new_id,))
        user_row = dict(cursor.fetchone())
        
        token = create_access_token(data={"sub": str(new_id), "email": email_clean, "name": user_row["name"]})
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user_row
        }

@router.post("/login", response_model=TokenResponse)
def login(credentials: UserLogin):
    """Masuk ke akun privat dengan email & password untuk mendapatkan token JWT."""
    email_clean = credentials.email.strip().lower()
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, email, password_hash, created_at FROM users WHERE email = ?", (email_clean,))
        row = cursor.fetchone()
        if not row or not verify_password(credentials.password, row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email atau password salah",
                headers={"WWW-Authenticate": "Bearer"},
            )
            
        user_dict = {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "created_at": row["created_at"]
        }
        token = create_access_token(data={"sub": str(row["id"]), "email": email_clean, "name": row["name"]})
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user_dict
        }

@router.get("/me", response_model=UserResponse)
def get_current_user_profile(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Mengambil informasi profil akun yang sedang aktif."""
    return current_user

@router.post("/demo", response_model=TokenResponse)
def login_as_demo():
    """Login instan sebagai akun demo default (Budi Santoso)."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, email, created_at FROM users WHERE email = 'budi@jateng.id'")
        row = cursor.fetchone()
        if not row:
            # Fallback if first user
            cursor.execute("SELECT id, name, email, created_at FROM users ORDER BY id ASC LIMIT 1")
            row = cursor.fetchone()
            
        user_dict = dict(row)
        token = create_access_token(data={"sub": str(user_dict["id"]), "email": user_dict["email"], "name": user_dict["name"]})
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user_dict
        }
