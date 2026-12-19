"""SQLAlchemy models for projects, collaboration and operations."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import deferred
from ..core import Base, User


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Project(Base):
    __tablename__ = "ent_projects"
    id = Column(Integer, primary_key=True)
    code = Column(String(80), nullable=False, unique=True)
    title = Column(String(255), nullable=False)
    type = Column(String(40), nullable=False)
    industry = Column(String(120), nullable=False)
    budget = Column(String(120), nullable=False)
    agency = Column(String(255), nullable=False)
    deadline = Column(DateTime, nullable=False)
    businessStatus = Column(String(40), nullable=False, default="可申报")
    manageStatus = Column(String(40), nullable=False, default="待核验")
    source = Column(String(500), nullable=False)
    summary = Column(Text, nullable=False)
    requirements = Column(Text, nullable=False)
    qualifications = Column(Text, nullable=False)
    reviewNote = Column(Text)
    createdAt = Column(DateTime, nullable=False, default=now)
    updatedAt = Column(DateTime, nullable=False, default=now, onupdate=now)


class Plan(Base):
    __tablename__ = "ent_user_projects"
    __table_args__ = (UniqueConstraint("userId", "projectId"),)
    id = Column(Integer, primary_key=True)
    userId = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    projectId = Column(Integer, ForeignKey("ent_projects.id"), index=True, nullable=False)
    status = Column(String(40), nullable=False, default="准备中")
    collected = Column(Boolean, nullable=False, default=False)
    createdAt = Column(DateTime, nullable=False, default=now)
    updatedAt = Column(DateTime, nullable=False, default=now, onupdate=now)
    feedback = Column(String(30), default="none", nullable=False)
    planned = Column(Boolean, default=False, nullable=False)


class Achievement(Base):
    __tablename__ = "ent_achievements"
    id = Column(Integer, primary_key=True)
    userId = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    title = Column(String(255), nullable=False)
    type = Column(String(40), nullable=False)
    year = Column(Integer, nullable=False)
    description = Column(Text, nullable=False)
    status = Column(String(40), nullable=False, default="active")
    referenceCount = Column(Integer, nullable=False, default=0)
    createdAt = Column(DateTime, nullable=False, default=now)


class Task(Base):
    __tablename__ = "ent_tasks"
    id = Column(Integer, primary_key=True)
    userId = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    projectId = Column(Integer, ForeignKey("ent_projects.id"), index=True)
    title = Column(String(255), nullable=False)
    type = Column(String(80), nullable=False)
    status = Column(String(40), nullable=False, default="pending")
    priority = Column(String(40), nullable=False, default="中")
    link = Column(String(500), nullable=False)
    createdAt = Column(DateTime, nullable=False, default=now)


class Notice(Base):
    __tablename__ = "ent_notifications"
    id = Column(Integer, primary_key=True)
    userId = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    type = Column(String(40), nullable=False)
    isRead = Column(Boolean, nullable=False, default=False)
    required = Column(Boolean, nullable=False, default=False)
    link = Column(String(500), nullable=False, default="")
    createdAt = Column(DateTime, nullable=False, default=now)


class Draft(Base):
    __tablename__ = "ent_drafts"
    __table_args__ = (UniqueConstraint("userId", "projectId"),)
    id = Column(Integer, primary_key=True)
    userId = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    projectId = Column(Integer, ForeignKey("ent_projects.id"), index=True, nullable=False)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    polishedContent = Column(Text)
    version = Column(Integer, nullable=False, default=1)
    step = Column(Integer, nullable=False, default=1)
    reviewStatus = Column(String(40), nullable=False, default="未审查")
    reviewReport = Column(Text)
    locked = Column(Boolean, nullable=False, default=False)
    updatedAt = Column(DateTime, nullable=False, default=now, onupdate=now)


class Consultation(Base):
    __tablename__ = "ent_consultations"
    id = Column(Integer, primary_key=True)
    requirementNo = Column(String(80), nullable=False, unique=True)
    userId = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    projectId = Column(Integer, ForeignKey("ent_projects.id"), index=True, nullable=False)
    consultantId = Column(Integer, ForeignKey(User.id), index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    budget = Column(Integer, nullable=False)
    status = Column(String(40), nullable=False, default="待支付")
    paymentStatus = Column(String(40), nullable=False, default="未支付")
    progress = Column(Integer, nullable=False, default=0)
    deliverable = Column(Text)
    rating = Column(Integer)
    review = Column(Text)
    expectedAt = Column(DateTime, nullable=False)
    createdAt = Column(DateTime, nullable=False, default=now)
    updatedAt = Column(DateTime, nullable=False, default=now, onupdate=now)


class WorkspaceMessage(Base):
    __tablename__ = "ent_workspace_messages"
    id = Column(Integer, primary_key=True)
    consultationId = Column(Integer, ForeignKey("ent_consultations.id"), index=True, nullable=False)
    senderId = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    senderName = Column(String(80), nullable=False)
    content = Column(Text, nullable=False)
    kind = Column(String(40), nullable=False, default="text")
    createdAt = Column(DateTime, nullable=False, default=now)


class Conversation(Base):
    __tablename__ = "ent_conversations"
    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    type = Column(String(40), nullable=False, default="single")
    createdBy = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    projectId = Column(Integer, ForeignKey("ent_projects.id"), index=True)
    memberIds = Column(JSON, nullable=False)
    announcement = Column(Text, nullable=False)
    source = Column(String(255), nullable=False, default="")
    createdAt = Column(DateTime, nullable=False, default=now)


class ChatMessage(Base):
    __tablename__ = "ent_chat_messages"
    id = Column(Integer, primary_key=True)
    conversationId = Column(Integer, ForeignKey("ent_conversations.id"), index=True, nullable=False)
    senderId = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    senderName = Column(String(80), nullable=False)
    content = Column(Text, nullable=False)
    recalled = Column(Boolean, nullable=False, default=False)
    createdAt = Column(DateTime, nullable=False, default=now)


class Attachment(Base):
    __tablename__ = "ent_files"
    id = Column(Integer, primary_key=True)
    key = Column(String(700), nullable=False, unique=True)
    ownerId = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    projectId = Column(Integer, ForeignKey("ent_projects.id"), index=True)
    consultationId = Column(Integer, ForeignKey("ent_consultations.id"), index=True)
    name = Column(String(512), nullable=False)
    size = Column(Integer, nullable=False)
    contentType = Column(String(160), nullable=False)
    createdAt = Column(DateTime, nullable=False, default=now)
    data = deferred(Column(LargeBinary, nullable=False))


class Policy(Base):
    __tablename__ = "ent_policies"
    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    category = Column(String(80), nullable=False)
    summary = Column(Text, nullable=False)
    content = Column(Text, nullable=False)
    status = Column(String(40), nullable=False, default="草稿")
    aiInterpretation = Column(Text)
    publishedAt = Column(DateTime)
    createdAt = Column(DateTime, nullable=False, default=now)
    updatedAt = Column(DateTime, nullable=False, default=now, onupdate=now)


class AgentSession(Base):
    __tablename__ = "ent_agent_sessions"
    id = Column(Integer, primary_key=True)
    userId = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    title = Column(String(255), nullable=False)
    mode = Column(String(40), nullable=False, default="快速")
    createdAt = Column(DateTime, nullable=False, default=now)


class AgentMessage(Base):
    __tablename__ = "ent_agent_messages"
    id = Column(Integer, primary_key=True)
    sessionId = Column(Integer, ForeignKey("ent_agent_sessions.id"), index=True, nullable=False)
    role = Column(String(40), nullable=False)
    content = Column(Text, nullable=False)
    citations = Column(JSON, nullable=False)
    feedback = Column(String(40), nullable=False, default="none")
    createdAt = Column(DateTime, nullable=False, default=now)


class Knowledge(Base):
    __tablename__ = "ent_knowledge"
    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    source = Column(String(255), nullable=False)
    status = Column(String(40), nullable=False, default="待审核")
    createdBy = Column(Integer, ForeignKey(User.id), index=True, nullable=False)
    createdAt = Column(DateTime, nullable=False, default=now)


class Log(Base):
    __tablename__ = "ent_logs"
    id = Column(Integer, primary_key=True)
    traceId = Column(String(100), nullable=False)
    actorId = Column(Integer, ForeignKey(User.id), index=True)
    actorName = Column(String(80), nullable=False)
    action = Column(String(120), nullable=False)
    resource = Column(String(120), nullable=False)
    beforeValue = Column(JSON)
    afterValue = Column(JSON)
    source = Column(String(80), nullable=False)
    createdAt = Column(DateTime, nullable=False, default=now)


class Config(Base):
    __tablename__ = "ent_configs"
    key = Column(String(120), primary_key=True)
    value = Column(JSON, nullable=False)
    updatedAt = Column(DateTime, nullable=False, default=now, onupdate=now)
