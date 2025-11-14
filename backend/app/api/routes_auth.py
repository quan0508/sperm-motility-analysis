from fastapi import APIRouter, Depends, HTTPException, status, Form
from fastapi.security import OAuth2PasswordRequestForm
from ..db.mongo import get_db
from ..core.security import hash_password, verify_password, create_access_token
from ..schemas.auth import UserCreate, UserOut, TokenOut
from bson import ObjectId
from pymongo.errors import DuplicateKeyError, ServerSelectionTimeoutError

router = APIRouter()


@router.post("/register", response_model=UserOut)
async def register(payload: UserCreate, db=Depends(get_db)):
    try:
        # Pre-check for existing user
        existing = await db["users"].find_one({"email": payload.email})
        if existing:
            raise HTTPException(status_code=400, detail="Email already registered")
        
        hashed = hash_password(payload.password)
        doc = {"email": payload.email, "password_hash": hashed}
        result = await db["users"].insert_one(doc)
        return {"id": str(result.inserted_id), "email": payload.email}
    except DuplicateKeyError:
        raise HTTPException(status_code=400, detail="Email already registered")
    except ServerSelectionTimeoutError:
        raise HTTPException(status_code=503, detail="Database unavailable")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Registration failed: {str(e)}")


@router.post("/login", response_model=TokenOut)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db=Depends(get_db)):
    try:
        user = await db["users"].find_one({"email": form_data.username})
        if not user or not verify_password(form_data.password, user.get("password_hash", "")):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
        token = create_access_token(subject=str(user["_id"]))
        return {"access_token": token, "expires_in": 60 * 60}
    except ServerSelectionTimeoutError:
        raise HTTPException(status_code=503, detail="Database unavailable")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Login failed: {str(e)}")
