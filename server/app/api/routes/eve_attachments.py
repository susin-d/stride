import asyncio

from fastapi import APIRouter, File, UploadFile

from app.core.dependencies import CurrentUserId
from app.core.errors import bad_request
from app.schemas.eve import EveAttachment
from app.services.attachments import MAX_FILE_BYTES, AttachmentError, read_attachment

router = APIRouter(prefix="/eve/attachments")


@router.post("", response_model=EveAttachment)
async def read_file(user_id: CurrentUserId, file: UploadFile = File(...)):
    """The text of a document or table, in the shape in which it is sent with a message."""
    name = (file.filename or "file")[:255]
    data = await file.read(MAX_FILE_BYTES + 1)
    try:
        text = await asyncio.to_thread(read_attachment, user_id, name, data)
    except AttachmentError as error:
        raise bad_request(str(error)) from error
    return EveAttachment(name=name, mime_type=(file.content_type or "")[:127], size=len(data), text=text)
