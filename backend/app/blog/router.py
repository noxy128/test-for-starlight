from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from sqlalchemy.orm import selectinload
from app.database import get_async_session as get_db
from app.blog.models import BlogPost, BlogTag
from app.auth.models import User
from app.auth.dependencies import get_current_active_user, get_current_admin_user as get_current_admin, get_optional_user
from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Generic, TypeVar
from datetime import datetime


T = TypeVar('T')

class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int


router = APIRouter(prefix="/blog", tags=["blog"])


# Schemas
class BlogPostBase(BaseModel):
    slug: str
    title: str
    excerpt: Optional[str] = None
    content: str  # Markdown
    cover_image: Optional[str] = None
    tags: List[str] = []
    status: str = "draft"


class BlogPostCreate(BlogPostBase):
    pass


class BlogPostUpdate(BaseModel):
    title: Optional[str] = None
    excerpt: Optional[str] = None
    content: Optional[str] = None
    cover_image: Optional[str] = None
    tags: Optional[List[str]] = None
    status: Optional[str] = None


class BlogPostResponse(BaseModel):
    id: int
    slug: str
    title: str
    excerpt: Optional[str]
    content: str
    content_html: str
    cover_image: Optional[str]
    status: str
    author_id: Optional[str] = None
    author_name: Optional[str]
    author_avatar_url: Optional[str]
    published_at: Optional[datetime]
    created_at: datetime
    updated_at: Optional[datetime]
    tags: List[str]

    model_config = ConfigDict(from_attributes=True)


class BlogPostListResponse(BaseModel):
    id: int
    slug: str
    title: str
    excerpt: Optional[str]
    cover_image: Optional[str]
    status: str
    author_name: Optional[str]
    author_avatar_url: Optional[str]
    published_at: Optional[datetime]
    read_time: int  # minutes
    tags: List[str]

    model_config = ConfigDict(from_attributes=True)


def estimate_read_time(content: str) -> int:
    """Estimate reading time in minutes."""
    words = len(content.split())
    return max(1, round(words / 200))


def markdown_to_html(markdown: str) -> str:
    """Convert markdown to HTML (stub - use python-markdown in production)."""
    # In production, use: import markdown; return markdown.markdown(markdown, extensions=['fenced_code', 'tables', 'toc'])
    return markdown  # Placeholder


def get_tag_names(post: BlogPost) -> List[str]:
    """Extract tag names from blog post tags relationship."""
    return [tag.name for tag in post.tags] if post.tags else []


def get_author_name(post: BlogPost) -> Optional[str]:
    """Get author display name."""
    if post.author:
        return post.author.full_name or post.author.email.split("@")[0]
    return None


def get_author_avatar(post: BlogPost) -> Optional[str]:
    """Get author avatar URL."""
    if post.author:
        return post.author.avatar_url
    return None


# Public endpoints
@router.get("", response_model=PaginatedResponse[BlogPostListResponse])
async def list_posts(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    tag: Optional[str] = None,
    search: Optional[str] = None,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db)
):
    """List blog posts with filters."""
    query = select(BlogPost).options(
        selectinload(BlogPost.tags),
        selectinload(BlogPost.author)
    ).where(BlogPost.status == "published")

    if tag:
        query = query.join(BlogPost.tags).where(BlogTag.slug == tag)

    if search:
        search_term = f"%{search}%"
        query = query.where(
            or_(
                BlogPost.title.ilike(search_term),
                BlogPost.excerpt.ilike(search_term),
                BlogPost.content.ilike(search_term)
            )
        )

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    count_result = await db.execute(count_query)
    total = count_result.scalar()

    # Get paginated
    query = query.order_by(BlogPost.published_at.desc().nullslast(), BlogPost.created_at.desc())
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    result = await db.execute(query)
    posts = result.scalars().all()

    # Transform to list response
    items = [
        BlogPostListResponse(
            id=p.id,
            slug=p.slug,
            title=p.title,
            excerpt=p.excerpt,
            cover_image=p.cover_image,
            status=p.status,
            author_name=get_author_name(p),
            author_avatar_url=get_author_avatar(p),
            published_at=p.published_at,
            read_time=estimate_read_time(p.content),
            tags=get_tag_names(p)
        )
        for p in posts
    ]

    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )


@router.get("/tags", response_model=List[dict])
async def list_tags(db: AsyncSession = Depends(get_db)):
    """List all tags with post counts."""
    result = await db.execute(
        select(BlogTag.name, func.count(BlogPost.id))
        .join(BlogTag.posts)
        .where(BlogPost.status == "published")
        .group_by(BlogTag.name)
        .order_by(func.count(BlogPost.id).desc())
    )
    return [{"tag": row[0], "count": row[1]} for row in result.all()]


@router.get("/featured", response_model=Optional[BlogPostListResponse])
async def get_featured_post(db: AsyncSession = Depends(get_db)):
    """Get most recent published post as featured."""
    result = await db.execute(
        select(BlogPost).options(
            selectinload(BlogPost.tags),
            selectinload(BlogPost.author)
        ).where(BlogPost.status == "published")
        .order_by(BlogPost.published_at.desc())
        .limit(1)
    )
    post = result.scalar_one_or_none()

    if not post:
        return None

    return BlogPostListResponse(
        id=post.id,
        slug=post.slug,
        title=post.title,
        excerpt=post.excerpt,
        cover_image=post.cover_image,
        status=post.status,
        author_name=get_author_name(post),
        author_avatar_url=get_author_avatar(post),
        published_at=post.published_at,
        read_time=estimate_read_time(post.content),
        tags=get_tag_names(post)
    )


@router.get("/{slug}", response_model=BlogPostResponse)
async def get_post(
    slug: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db)
):
    """Get blog post by slug."""
    query = select(BlogPost).options(
        selectinload(BlogPost.tags),
        selectinload(BlogPost.author)
    ).where(BlogPost.slug == slug)

    # Unpublished posts only visible to author/admin
    if not (current_user and current_user.role == "admin"):
        query = query.where(BlogPost.status == "published")

    result = await db.execute(query)
    post = result.scalar_one_or_none()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    return BlogPostResponse(
        id=post.id,
        slug=post.slug,
        title=post.title,
        excerpt=post.excerpt,
        content=post.content,
        content_html=markdown_to_html(post.content),
        cover_image=post.cover_image,
        status=post.status,
        author_id=str(post.author_id) if post.author_id else None,
        author_name=get_author_name(post),
        author_avatar_url=get_author_avatar(post),
        published_at=post.published_at,
        created_at=post.created_at,
        updated_at=post.updated_at,
        tags=get_tag_names(post)
    )


# Admin endpoints
@router.post("", response_model=BlogPostResponse, status_code=status.HTTP_201_CREATED)
async def create_post(
    post_data: BlogPostCreate,
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Create blog post (admin only)."""
    # Check slug uniqueness
    result = await db.execute(select(BlogPost).where(BlogPost.slug == post_data.slug))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Post slug already exists")

    # Create post
    post = BlogPost(
        slug=post_data.slug,
        title=post_data.title,
        excerpt=post_data.excerpt,
        content=post_data.content,
        cover_image=post_data.cover_image,
        status=post_data.status,
        author_id=current_user.id,
    )

    # Handle tags
    if post_data.tags:
        for tag_name in post_data.tags:
            # Get or create tag
            tag_result = await db.execute(select(BlogTag).where(BlogTag.name == tag_name))
            tag = tag_result.scalar_one_or_none()
            if not tag:
                tag = BlogTag(
                    name=tag_name,
                    slug=tag_name.lower().replace(" ", "-"),
                )
                db.add(tag)
                await db.flush()
            post.tags.append(tag)

    db.add(post)
    await db.commit()
    await db.refresh(post)

    # Reload with relationships
    result = await db.execute(
        select(BlogPost).options(
            selectinload(BlogPost.tags),
            selectinload(BlogPost.author)
        ).where(BlogPost.id == post.id)
    )
    post = result.scalar_one()

    return BlogPostResponse(
        id=post.id,
        slug=post.slug,
        title=post.title,
        excerpt=post.excerpt,
        content=post.content,
        content_html=markdown_to_html(post.content),
        cover_image=post.cover_image,
        status=post.status,
        author_id=str(post.author_id) if post.author_id else None,
        author_name=get_author_name(post),
        author_avatar_url=get_author_avatar(post),
        published_at=post.published_at,
        created_at=post.created_at,
        updated_at=post.updated_at,
        tags=get_tag_names(post)
    )


@router.patch("/{post_id}", response_model=BlogPostResponse)
async def update_post(
    post_id: int,
    post_update: BlogPostUpdate,
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Update blog post (admin only)."""
    result = await db.execute(
        select(BlogPost).options(
            selectinload(BlogPost.tags),
            selectinload(BlogPost.author)
        ).where(BlogPost.id == post_id)
    )
    post = result.scalar_one_or_none()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    update_data = post_update.model_dump(exclude_unset=True)

    # Handle tags separately
    if "tags" in update_data:
        tag_names = update_data.pop("tags")
        # Clear existing tags
        post.tags.clear()
        # Add new tags
        if tag_names:
            for tag_name in tag_names:
                tag_result = await db.execute(select(BlogTag).where(BlogTag.name == tag_name))
                tag = tag_result.scalar_one_or_none()
                if not tag:
                    tag = BlogTag(
                        name=tag_name,
                        slug=tag_name.lower().replace(" ", "-"),
                    )
                    db.add(tag)
                    await db.flush()
                post.tags.append(tag)

    # Handle status change to published
    if update_data.get("status") == "published" and post.status != "published":
        update_data["published_at"] = datetime.now()
    elif update_data.get("status") == "draft" and post.status == "published":
        update_data["published_at"] = None

    for field, value in update_data.items():
        setattr(post, field, value)

    post.updated_at = datetime.now()
    await db.commit()
    await db.refresh(post)

    # Reload with relationships
    result = await db.execute(
        select(BlogPost).options(
            selectinload(BlogPost.tags),
            selectinload(BlogPost.author)
        ).where(BlogPost.id == post.id)
    )
    post = result.scalar_one()

    return BlogPostResponse(
        id=post.id,
        slug=post.slug,
        title=post.title,
        excerpt=post.excerpt,
        content=post.content,
        content_html=markdown_to_html(post.content),
        cover_image=post.cover_image,
        status=post.status,
        author_id=str(post.author_id) if post.author_id else None,
        author_name=get_author_name(post),
        author_avatar_url=get_author_avatar(post),
        published_at=post.published_at,
        created_at=post.created_at,
        updated_at=post.updated_at,
        tags=get_tag_names(post)
    )


@router.delete("/{post_id}", response_model=dict)
async def delete_post(
    post_id: int,
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Delete blog post (admin only)."""
    result = await db.execute(select(BlogPost).where(BlogPost.id == post_id))
    post = result.scalar_one_or_none()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    await db.delete(post)
    await db.commit()

    return {"message": "Post deleted"}


@router.post("/{post_id}/publish", response_model=BlogPostResponse)
async def publish_post(
    post_id: int,
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Publish a draft post."""
    result = await db.execute(
        select(BlogPost).options(
            selectinload(BlogPost.tags),
            selectinload(BlogPost.author)
        ).where(BlogPost.id == post_id)
    )
    post = result.scalar_one_or_none()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    post.status = "published"
    post.published_at = datetime.now()
    post.updated_at = datetime.now()
    await db.commit()
    await db.refresh(post)

    return BlogPostResponse(
        id=post.id,
        slug=post.slug,
        title=post.title,
        excerpt=post.excerpt,
        content=post.content,
        content_html=markdown_to_html(post.content),
        cover_image=post.cover_image,
        status=post.status,
        author_id=str(post.author_id) if post.author_id else None,
        author_name=get_author_name(post),
        author_avatar_url=get_author_avatar(post),
        published_at=post.published_at,
        created_at=post.created_at,
        updated_at=post.updated_at,
        tags=get_tag_names(post)
    )


@router.post("/{post_id}/unpublish", response_model=BlogPostResponse)
async def unpublish_post(
    post_id: int,
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Unpublish a post."""
    result = await db.execute(
        select(BlogPost).options(
            selectinload(BlogPost.tags),
            selectinload(BlogPost.author)
        ).where(BlogPost.id == post_id)
    )
    post = result.scalar_one_or_none()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    post.status = "draft"
    post.published_at = None
    post.updated_at = datetime.now()
    await db.commit()
    await db.refresh(post)

    return BlogPostResponse(
        id=post.id,
        slug=post.slug,
        title=post.title,
        excerpt=post.excerpt,
        content=post.content,
        content_html=markdown_to_html(post.content),
        cover_image=post.cover_image,
        status=post.status,
        author_id=str(post.author_id) if post.author_id else None,
        author_name=get_author_name(post),
        author_avatar_url=get_author_avatar(post),
        published_at=post.published_at,
        created_at=post.created_at,
        updated_at=post.updated_at,
        tags=get_tag_names(post)
    )