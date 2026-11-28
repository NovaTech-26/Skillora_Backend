from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from .database import get_db
from . import models, schemas, auth
from .dependencies import get_current_user
from .services.file_service import save_upload_file, delete_file

app = FastAPI(title="CareerPilot API")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health")
async def health_check():
    return {"status": "ok"}

# 1. User Registration
@app.post("/api/auth/register", response_model=schemas.UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(user_data: schemas.UserCreate, db: Session = Depends(get_db)):
    # Check if email already exists
    existing_user = db.query(models.User).filter(models.User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    hashed_pwd = auth.hash_password(user_data.password)
    new_user = models.User(
        full_name=user_data.full_name,
        email=user_data.email,
        password_hash=hashed_pwd
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # Automatically create an empty student profile linked to this user
    new_profile = models.StudentProfile(user_id=new_user.user_id)
    db.add(new_profile)
    db.commit()

    return new_user

# 2. User Login - Returns JWT Token
@app.post("/api/auth/token", response_model=schemas.Token)
def login_user(user_data: schemas.UserCreate, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == user_data.email).first()
    if not user or not auth.verify_password(user_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    access_token = auth.create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}

# 3. Get Student Profile by user_id
@app.get("/api/profile/{user_id}", response_model=schemas.StudentProfileResponse)
def get_profile(user_id: int, db: Session = Depends(get_db)):
    profile = db.query(models.StudentProfile).filter(models.StudentProfile.user_id == user_id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found for this user"
        )
    return profile

# 4. Update Student Profile by user_id
@app.put("/api/profile/{user_id}", response_model=schemas.StudentProfileResponse)
def update_profile(user_id: int, profile_update: schemas.StudentProfileUpdate, db: Session = Depends(get_db)):
    profile = db.query(models.StudentProfile).filter(models.StudentProfile.user_id == user_id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found for this user"
        )

    for key, value in profile_update.model_dump(exclude_unset=True).items():
        setattr(profile, key, value)

    db.commit()
    db.refresh(profile)
    return profile

# 5. Upload Resume
@app.post("/api/resumes/upload", response_model=schemas.ResumeResponse, status_code=status.HTTP_201_CREATED)
def upload_resume(
    file: UploadFile = File(...),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Save file securely
    original_filename, file_path, file_type = save_upload_file(file)

    # Create resume record
    new_resume = models.Resume(
        user_id=current_user.user_id,
        file_name=original_filename,
        file_path=file_path,
        file_type=file_type
    )
    db.add(new_resume)
    db.commit()
    db.refresh(new_resume)

    return new_resume

# 6. List User's Resumes
@app.get("/api/resumes", response_model=list[schemas.ResumeResponse])
def list_resumes(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    resumes = db.query(models.Resume).filter(models.Resume.user_id == current_user.user_id).all()
    return resumes

# 7. Get Single Resume (ownership verified)
@app.get("/api/resumes/{resume_id}", response_model=schemas.ResumeResponse)
def get_resume(
    resume_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    resume = db.query(models.Resume).filter(
        models.Resume.resume_id == resume_id,
        models.Resume.user_id == current_user.user_id
    ).first()
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )
    return resume

# 8. Delete Resume (ownership verified + file cleanup)
@app.delete("/api/resumes/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    resume = db.query(models.Resume).filter(
        models.Resume.resume_id == resume_id,
        models.Resume.user_id == current_user.user_id
    ).first()
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )

    # Delete physical file
    delete_file(resume.file_path)

    # Delete database record
    db.delete(resume)
    db.commit()

    return None