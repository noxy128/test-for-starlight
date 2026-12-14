from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.blog.models import PostStatus


class BlogTagResponse(BaseModel):
    id: int
    name: str
    slug: str
    color: str
    
    class Config:
        from_attributes = True


class BlogPostBase(BaseModel):
    title: str
    slug: str
    excerpt: Optional[str] = None
    content: str
    cover_image: Optional[str] = None
    status: PostStatus = PostStatus.DRAFT
    tag_ids: List[int] = []


class BlogPostCreate(BlogPostBase):
    pass


class BlogPostUpdate(BaseModel):
    title: Optional[str] = None
    slug: Optional[str] = None
    excerpt: Optional[str] = None
    content: Optional[str] = None
    cover_image: Optional[str] = None
    status: Optional[PostStatus] = None
    tag_ids: Optional[List[int]] = None


class BlogPostResponse(BlogPostBase):
    id: int
    status: PostStatus
    author_id: Optional[int] = None
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    tags: List[BlogTagResponse] = []
    
    class Config:
        from_attributes = True


class BlogPostListResponse(BaseModel):
    id: int
    slug: str
    title: str
    excerpt: Optional[str] = None
    cover_image: Optional[str] = None
    status: PostStatus
    published_at: Optional[datetime] = None
    created_at: datetime
    tags: List[BlogTagResponse] = []
    
    class Config:
        from_attributes = True