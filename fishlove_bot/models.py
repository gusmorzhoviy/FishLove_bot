from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text
from database import Base
from datetime import datetime

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True)
    username = Column(String)
    first_name = Column(String)
    region = Column(String, default="Не указан")
    total_weight = Column(Float, default=0.0)
    total_catches = Column(Integer, default=0)
    success_rate = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_active = Column(DateTime, default=datetime.utcnow)

class FishingTrip(Base):
    __tablename__ = "fishing_trips"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer)
    date = Column(DateTime, default=datetime.utcnow)
    location = Column(String)
    latitude = Column(Float)
    longitude = Column(Float)
    bait = Column(String)
    fish_type = Column(String)
    weight = Column(Float)
    quantity = Column(Integer)
    notes = Column(Text)
    success = Column(Boolean, default=True)
    photo_id = Column(String)

class Achievement(Base):
    __tablename__ = "achievements"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer)
    name = Column(String)
    description = Column(String)
    earned_at = Column(DateTime, default=datetime.utcnow)

class FishingSpot(Base):
    __tablename__ = "fishing_spots"
    
    id = Column(Integer, primary_key=True)
    name = Column(String)
    latitude = Column(Float)
    longitude = Column(Float)
    region = Column(String)
    created_by = Column(Integer)
    rating = Column(Float, default=0.0)
    reviews_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

class SpotReview(Base):
    __tablename__ = "spot_reviews"
    
    id = Column(Integer, primary_key=True)
    spot_id = Column(Integer)
    user_id = Column(Integer)
    rating = Column(Integer)
    comment = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

class CommunityPost(Base):
    __tablename__ = "community_posts"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer)
    title = Column(String)
    content = Column(Text)
    photo_id = Column(String)
    likes = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

class Donation(Base):
    __tablename__ = "donations"
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer)
    amount = Column(Float)
    message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    processed = Column(Boolean, default=False)