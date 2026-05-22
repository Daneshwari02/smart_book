import csv
import io
import json
import re
import sqlite3
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Response
from fastapi.responses import StreamingResponse

from app.database import get_db
from app.routes.auth_routes import get_current_user
from app.models import ContactCreate, ContactUpdate, ContactResponse
from app.search import search_manager

router = APIRouter(prefix="/api/contacts", tags=["contacts"])

def ensure_user_indexed(user_id: int):
    """Ensures that the user's contacts are loaded into the in-memory search index."""
    idx = search_manager.get_user_index(user_id)
    # If the index is empty, try loading from the database
    if not idx.contacts_data:
        with get_db() as conn:
            rows = conn.execute(
                "SELECT id, name, phone, email, company, address, tags, is_favorite, created_at, updated_at "
                "FROM contacts WHERE user_id = ?",
                (user_id,)
            ).fetchall()
            
            contacts = []
            for row in rows:
                c = dict(row)
                c["is_favorite"] = bool(c["is_favorite"])
                contacts.append(c)
                
            search_manager.load_user_contacts(user_id, contacts)

@router.get("", response_model=List[ContactResponse])
def get_contacts(
    tag: Optional[str] = None,
    favorite: Optional[bool] = None,
    sort_by: Optional[str] = "name",  # name, company, created_at
    order: Optional[str] = "asc",     # asc, desc
    user_id: int = Depends(get_current_user)
):
    """Retrieves all contacts with optional filtering and sorting."""
    ensure_user_indexed(user_id)
    idx = search_manager.get_user_index(user_id)
    
    contacts = list(idx.contacts_data.values())
    
    # 1. Filter by favorite
    if favorite is not None:
        contacts = [c for c in contacts if c["is_favorite"] == favorite]
        
    # 2. Filter by tag
    if tag:
        tag_lower = tag.strip().lower()
        filtered = []
        for c in contacts:
            c_tags = [t.strip().lower() for t in (c.get("tags") or "").split(",") if t.strip()]
            if tag_lower in c_tags:
                filtered.append(c)
        contacts = filtered

    # 3. Sort
    reverse = (order == "desc")
    if sort_by == "company":
        contacts.sort(key=lambda x: (x.get("company") or "").lower(), reverse=reverse)
    elif sort_by == "created_at":
        contacts.sort(key=lambda x: x.get("created_at") or "", reverse=reverse)
    else:  # Sort by name as default
        contacts.sort(key=lambda x: (x.get("name") or "").lower(), reverse=reverse)
        
    return contacts

@router.get("/search", response_model=List[ContactResponse])
def search_contacts(
    q: str = "",
    user_id: int = Depends(get_current_user)
):
    """Performs instant search using the in-memory Trie/Inverted Index (prefix + fuzzy + relevance scoring)."""
    ensure_user_indexed(user_id)
    idx = search_manager.get_user_index(user_id)
    
    # Get sorted (contact_id, score) results
    scored_results = idx.search(q)
    
    # Map back to contact details
    results = []
    for cid, _ in scored_results:
        if cid in idx.contacts_data:
            results.append(idx.contacts_data[cid])
            
    return results

@router.get("/suggestions")
def get_search_suggestions(
    q: str = "",
    user_id: int = Depends(get_current_user)
):
    """Retrieves autocomplete/typeahead search suggestions based on indexed prefixes."""
    ensure_user_indexed(user_id)
    idx = search_manager.get_user_index(user_id)
    suggestions = idx.get_suggestions(q, limit=6)
    return {"suggestions": suggestions}

@router.get("/tags", response_model=List[str])
def get_all_tags(user_id: int = Depends(get_current_user)):
    """Retrieves a list of all unique contact tags/categories for the user."""
    ensure_user_indexed(user_id)
    idx = search_manager.get_user_index(user_id)
    
    all_tags = set()
    for c in idx.contacts_data.values():
        c_tags = [t.strip() for t in (c.get("tags") or "").split(",") if t.strip()]
        all_tags.update(c_tags)
        
    return sorted(list(all_tags))

@router.get("/export")
def export_contacts(
    format: str = "json",  # json or csv
    user_id: int = Depends(get_current_user)
):
    """Exports the user's contacts list in JSON or CSV format."""
    ensure_user_indexed(user_id)
    idx = search_manager.get_user_index(user_id)
    contacts = list(idx.contacts_data.values())
    
    if format.lower() == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Name", "Phone", "Email", "Company", "Address", "Tags", "Is_Favorite", "Created_At"])
        for c in contacts:
            writer.writerow([
                c.get("name", ""),
                c.get("phone", ""),
                c.get("email") or "",
                c.get("company") or "",
                c.get("address") or "",
                c.get("tags") or "",
                "1" if c.get("is_favorite") else "0",
                c.get("created_at", "")
            ])
        response_data = output.getvalue()
        output.close()
        return StreamingResponse(
            io.BytesIO(response_data.encode("utf-8")),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=contacts.csv"}
        )
    else:
        clean_list = []
        for c in contacts:
            clean_list.append({
                "name": c["name"],
                "phone": c["phone"],
                "email": c.get("email"),
                "company": c.get("company"),
                "address": c.get("address"),
                "tags": c.get("tags"),
                "is_favorite": c["is_favorite"]
            })
        json_data = json.dumps(clean_list, indent=2)
        return StreamingResponse(
            io.BytesIO(json_data.encode("utf-8")),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=contacts.json"}
        )

@router.get("/{contact_id}", response_model=ContactResponse)
def get_contact(contact_id: int, user_id: int = Depends(get_current_user)):
    """Retrieves a single contact's details."""
    ensure_user_indexed(user_id)
    idx = search_manager.get_user_index(user_id)
    
    contact = idx.contacts_data.get(contact_id)
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
    return contact

@router.post("", response_model=ContactResponse, status_code=status.HTTP_201_CREATED)
def create_contact(payload: ContactCreate, user_id: int = Depends(get_current_user)):
    """Creates a new contact, checks for duplicates, and updates the in-memory search index."""
    ensure_user_indexed(user_id)
    
    name = payload.name.strip()
    phone = payload.phone.strip()
    email = payload.email.strip() if payload.email else None
    company = payload.company.strip() if payload.company else None
    address = payload.address.strip() if payload.address else None
    tags = payload.tags.strip() if payload.tags else None
    is_favorite = 1 if payload.is_favorite else 0
    
    # Handle duplicates: check if contact with same name and phone number already exists
    with get_db() as conn:
        dup = conn.execute(
            "SELECT id FROM contacts WHERE user_id = ? AND name = ? AND phone = ?",
            (user_id, name, phone)
        ).fetchone()
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A contact with this name and phone number already exists"
            )
            
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO contacts (user_id, name, phone, email, company, address, tags, is_favorite) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, name, phone, email, company, address, tags, is_favorite)
        )
        contact_id = cursor.lastrowid
        
        # Query new entry to return full fields including auto-generated created_at
        row = conn.execute(
            "SELECT id, name, phone, email, company, address, tags, is_favorite, created_at, updated_at "
            "FROM contacts WHERE id = ?",
            (contact_id,)
        ).fetchone()
        
    c_dict = dict(row)
    c_dict["is_favorite"] = bool(c_dict["is_favorite"])
    
    # Sync with in-memory search engine
    idx = search_manager.get_user_index(user_id)
    idx.index_contact(c_dict)
    
    return c_dict

@router.put("/{contact_id}", response_model=ContactResponse)
def update_contact(contact_id: int, payload: ContactUpdate, user_id: int = Depends(get_current_user)):
    """Updates an existing contact and syncs details to the in-memory search index."""
    ensure_user_indexed(user_id)
    idx = search_manager.get_user_index(user_id)
    
    if contact_id not in idx.contacts_data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
        
    name = payload.name.strip()
    phone = payload.phone.strip()
    email = payload.email.strip() if payload.email else None
    company = payload.company.strip() if payload.company else None
    address = payload.address.strip() if payload.address else None
    tags = payload.tags.strip() if payload.tags else None
    is_favorite = 1 if payload.is_favorite else 0
    
    with get_db() as conn:
        # Check if the name and phone update conflicts with a DIFFERENT existing contact
        dup = conn.execute(
            "SELECT id FROM contacts WHERE user_id = ? AND name = ? AND phone = ? AND id != ?",
            (user_id, name, phone, contact_id)
        ).fetchone()
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another contact with this name and phone number already exists"
            )
            
        conn.execute(
            "UPDATE contacts SET name = ?, phone = ?, email = ?, company = ?, address = ?, tags = ?, "
            "is_favorite = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?",
            (name, phone, email, company, address, tags, is_favorite, contact_id, user_id)
        )
        
        row = conn.execute(
            "SELECT id, name, phone, email, company, address, tags, is_favorite, created_at, updated_at "
            "FROM contacts WHERE id = ?",
            (contact_id,)
        ).fetchone()
        
    c_dict = dict(row)
    c_dict["is_favorite"] = bool(c_dict["is_favorite"])
    
    # Sync with search engine
    idx.index_contact(c_dict)
    
    return c_dict

@router.delete("/{contact_id}")
def delete_contact(contact_id: int, user_id: int = Depends(get_current_user)):
    """Deletes a contact and syncs removal to the in-memory search index."""
    ensure_user_indexed(user_id)
    idx = search_manager.get_user_index(user_id)
    
    if contact_id not in idx.contacts_data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
        
    with get_db() as conn:
        conn.execute("DELETE FROM contacts WHERE id = ? AND user_id = ?", (contact_id, user_id))
        
    # Sync with search engine
    idx.unindex_contact(contact_id)
    
    return {"message": "Contact deleted successfully"}

@router.post("/{contact_id}/favorite", response_model=ContactResponse)
def toggle_favorite(contact_id: int, user_id: int = Depends(get_current_user)):
    """Convenience endpoint to toggle the favorite status of a contact."""
    ensure_user_indexed(user_id)
    idx = search_manager.get_user_index(user_id)
    
    contact = idx.contacts_data.get(contact_id)
    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")
        
    new_fav = 0 if contact["is_favorite"] else 1
    
    with get_db() as conn:
        conn.execute(
            "UPDATE contacts SET is_favorite = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?",
            (new_fav, contact_id, user_id)
        )
        row = conn.execute(
            "SELECT id, name, phone, email, company, address, tags, is_favorite, created_at, updated_at "
            "FROM contacts WHERE id = ?",
            (contact_id,)
        ).fetchone()
        
    c_dict = dict(row)
    c_dict["is_favorite"] = bool(c_dict["is_favorite"])
    
    # Sync index
    idx.index_contact(c_dict)
    
    return c_dict

@router.post("/import")
def import_contacts(
    file: UploadFile = File(...),
    user_id: int = Depends(get_current_user)
):
    """Imports contacts from JSON or CSV. Performs validation and returns import stats."""
    ensure_user_indexed(user_id)
    idx = search_manager.get_user_index(user_id)
    
    contents = file.file.read()
    filename = file.filename.lower()
    
    imported_contacts = []
    errors = []
    
    if filename.endswith(".json"):
        try:
            data = json.loads(contents.decode("utf-8"))
            if not isinstance(data, list):
                raise ValueError("JSON must contain an array of contacts")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to parse JSON file: {str(e)}")
            
        contacts_to_parse = data
        
    elif filename.endswith(".csv"):
        contacts_to_parse = []
        try:
            csv_text = contents.decode("utf-8")
            reader = csv.DictReader(io.StringIO(csv_text))
            for row in reader:
                # Convert csv field names to lowercase keys for flexibility
                normalized_row = {k.lower().strip(): v for k, v in row.items() if k}
                contacts_to_parse.append(normalized_row)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to parse CSV file: {str(e)}")
    else:
        raise HTTPException(status_code=400, detail="Only JSON and CSV formats are supported.")

    with get_db() as conn:
        for idx_pos, raw_c in enumerate(contacts_to_parse):
            # Parse field keys (support case insensitivity and mapping)
            name = raw_c.get("name", "").strip() if raw_c.get("name") else ""
            if not name:
                name = raw_c.get("full name", "").strip() if raw_c.get("full name") else ""
                
            phone = raw_c.get("phone", "").strip() if raw_c.get("phone") else ""
            if not phone:
                phone = raw_c.get("phone number", "").strip() if raw_c.get("phone number") else ""
                
            email = raw_c.get("email", "").strip() if raw_c.get("email") else None
            company = raw_c.get("company", "").strip() if raw_c.get("company") else None
            address = raw_c.get("address", "").strip() if raw_c.get("address") else None
            
            tags = raw_c.get("tags", "").strip() if raw_c.get("tags") else None
            if not tags:
                tags = raw_c.get("category", "").strip() if raw_c.get("category") else None
                
            is_fav_raw = raw_c.get("is_favorite") or raw_c.get("favorite")
            is_favorite = 0
            if is_fav_raw:
                if str(is_fav_raw).lower() in ("true", "1", "yes", "t"):
                    is_favorite = 1

            # Simple validations
            if not name or not phone:
                errors.append(f"Row {idx_pos + 1}: Missing name or phone number.")
                continue
                
            # Basic validation formatting
            if not re.match(r"^\+?[0-9\s\-()]+$", phone):
                errors.append(f"Row {idx_pos + 1} ({name}): Invalid phone number format.")
                continue
                
            if email and not re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", email):
                errors.append(f"Row {idx_pos + 1} ({name}): Invalid email format.")
                continue

            # Duplicate check
            dup = conn.execute(
                "SELECT id FROM contacts WHERE user_id = ? AND name = ? AND phone = ?",
                (user_id, name, phone)
            ).fetchone()
            if dup:
                errors.append(f"Row {idx_pos + 1} ({name}): Duplicate entry (already exists).")
                continue

            try:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO contacts (user_id, name, phone, email, company, address, tags, is_favorite) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (user_id, name, phone, email, company, address, tags, is_favorite)
                )
                cid = cursor.lastrowid
                
                # Load back complete row
                row = conn.execute(
                    "SELECT id, name, phone, email, company, address, tags, is_favorite, created_at, updated_at "
                    "FROM contacts WHERE id = ?",
                    (cid,)
                ).fetchone()
                
                c_dict = dict(row)
                c_dict["is_favorite"] = bool(c_dict["is_favorite"])
                imported_contacts.append(c_dict)
            except Exception as e:
                errors.append(f"Row {idx_pos + 1} ({name}): Save failed ({str(e)}).")

    # Add to in-memory search index
    idx = search_manager.get_user_index(user_id)
    for c in imported_contacts:
        idx.index_contact(c)

    return {
        "success_count": len(imported_contacts),
        "error_count": len(errors),
        "errors": errors
    }

