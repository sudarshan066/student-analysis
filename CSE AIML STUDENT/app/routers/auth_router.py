"""Authentication routes for Professor, Student, and HOD/Admin logins."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.database import get_db
from app.models import ProfessorProfile, StudentProfile, User
from app.schemas import LoginRequest, PasswordChangeRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate a user by user_code or email and optional expected portal role."""
    identifier = payload.identifier.strip()
    user = (
        db.query(User)
        .filter((User.user_code.ilike(identifier)) | (User.email.ilike(identifier)))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid ID/Email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact HOD/Admin.",
        )
    if payload.expected_role and user.role != payload.expected_role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"This portal is for {payload.expected_role.title()} login. Your account role is {user.role.title()}.",
        )

    token = create_access_token(user)
    return TokenResponse(
        access_token=token,
        role=user.role,
        user_code=user.user_code,
        full_name=user.full_name,
        email=user.email,
    )


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return authenticated user profile and role-specific metadata."""
    data = {
        "id": current_user.id,
        "user_code": current_user.user_code,
        "full_name": current_user.full_name,
        "email": current_user.email,
        "role": current_user.role,
    }
    if current_user.role == "professor":
        prof = db.query(ProfessorProfile).filter(ProfessorProfile.user_id == current_user.id).first()
        if prof:
            data["profile"] = {
                "professor_id": prof.id,
                "designation": prof.designation,
                "specialization": prof.specialization,
                "phone": prof.phone,
            }
    elif current_user.role == "student":
        stu = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
        if stu:
            data["profile"] = {
                "student_id": stu.id,
                "roll_number": stu.roll_number,
                "academic_year": stu.academic_year,
                "current_semester": stu.current_semester,
                "section": stu.section,
                "batch": stu.batch,
                "mentor_name": stu.mentor_name,
            }
    return data


@router.post("/change-password")
def change_password(
    payload: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update the signed-in user's password after verifying current password."""
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully."}
