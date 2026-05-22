// Main Phonebook Controller
const App = {
    contacts: [],
    currentFilter: "all", // "all", "favorites", or "tag:TagName"
    currentLayout: "grid", // "grid" or "list"
    activeQuery: "",
    searchDebounceTimer: null,
    autocompleteDebounceTimer: null,

    init() {
        this.setupTheme();
        this.setupEventListeners();
        this.setupImportDragAndDrop();
    },

    setupTheme() {
        const themeToggle = document.getElementById("theme-toggle");
        
        // Load initial theme from localStorage
        const savedTheme = localStorage.getItem("phonebook_theme") || "dark";
        document.documentElement.setAttribute("data-theme", savedTheme);
        
        themeToggle.addEventListener("click", () => {
            const currentTheme = document.documentElement.getAttribute("data-theme");
            const newTheme = currentTheme === "dark" ? "light" : "dark";
            
            document.documentElement.setAttribute("data-theme", newTheme);
            localStorage.setItem("phonebook_theme", newTheme);
            showToast(`Switched to ${newTheme} mode`, "info");
        });
    },

    setupEventListeners() {
        // --- Navigation ---
        document.getElementById("nav-all").addEventListener("click", (e) => {
            e.preventDefault();
            this.setFilter("all");
        });
        
        document.getElementById("nav-favorites").addEventListener("click", (e) => {
            e.preventDefault();
            this.setFilter("favorites");
        });

        // --- Search bar & Autocomplete ---
        const searchInput = document.getElementById("search-input");
        const searchClear = document.getElementById("search-clear");
        
        searchInput.addEventListener("input", () => {
            const query = searchInput.value;
            
            if (query.length > 0) {
                searchClear.classList.remove("hidden");
            } else {
                searchClear.classList.add("hidden");
                this.closeSuggestions();
            }
            
            // 1. Debounced Autocomplete Suggestions
            clearTimeout(this.autocompleteDebounceTimer);
            if (query.trim().length >= 1) {
                this.autocompleteDebounceTimer = setTimeout(() => {
                    this.fetchAutocompleteSuggestions(query);
                }, 100); // Fast suggestions
            }
            
            // 2. Debounced Real search query
            clearTimeout(this.searchDebounceTimer);
            this.searchDebounceTimer = setTimeout(() => {
                this.activeQuery = query.trim();
                this.fetchContacts();
            }, 250); // Small debounce to avoid typing latency
        });
        
        searchClear.addEventListener("click", () => {
            searchInput.value = "";
            searchClear.classList.add("hidden");
            this.activeQuery = "";
            this.closeSuggestions();
            this.fetchContacts();
            searchInput.focus();
        });

        // Close suggestions dropdown when clicking outside
        document.addEventListener("click", (e) => {
            const container = document.querySelector(".search-container");
            if (!container.contains(e.target)) {
                this.closeSuggestions();
            }
        });

        // --- Sorting ---
        document.getElementById("sort-select").addEventListener("change", () => {
            this.fetchContacts();
        });

        // --- Layout Switching ---
        const btnGrid = document.getElementById("layout-grid");
        const btnList = document.getElementById("layout-list");
        const gridContainer = document.getElementById("contacts-grid");
        
        btnGrid.addEventListener("click", () => {
            this.currentLayout = "grid";
            btnGrid.classList.add("active");
            btnList.classList.remove("active");
            gridContainer.classList.remove("list-layout");
            this.renderContactsList();
        });
        
        btnList.addEventListener("click", () => {
            this.currentLayout = "list";
            btnList.classList.add("active");
            btnGrid.classList.remove("active");
            gridContainer.classList.add("list-layout");
            this.renderContactsList();
        });

        // --- Modals Toggling ---
        const btnAdd = document.getElementById("btn-add-contact");
        const btnEmptyAdd = document.getElementById("btn-empty-add");
        
        const openContactModal = (contact = null) => {
            const modal = document.getElementById("contact-overlay");
            const form = document.getElementById("contact-form");
            form.reset();
            
            if (contact) {
                document.getElementById("modal-title").textContent = "Edit Contact";
                document.getElementById("contact-id").value = contact.id;
                document.getElementById("contact-name").value = contact.name;
                document.getElementById("contact-phone").value = contact.phone;
                document.getElementById("contact-email").value = contact.email || "";
                document.getElementById("contact-company").value = contact.company || "";
                document.getElementById("contact-address").value = contact.address || "";
                document.getElementById("contact-tags").value = contact.tags || "";
                document.getElementById("contact-is-favorite").checked = contact.is_favorite;
                document.getElementById("btn-save-contact").textContent = "Update Contact";
            } else {
                document.getElementById("modal-title").textContent = "New Contact";
                document.getElementById("contact-id").value = "";
                document.getElementById("contact-is-favorite").checked = false;
                document.getElementById("btn-save-contact").textContent = "Save Contact";
            }
            
            document.getElementById("contact-modal").classList.remove("hidden");
            document.getElementById("contact-name").focus();
        };

        btnAdd.addEventListener("click", () => openContactModal());
        btnEmptyAdd.addEventListener("click", () => openContactModal());

        // Close button logic for all modals
        document.querySelectorAll(".btn-close-modal").forEach(btn => {
            btn.addEventListener("click", () => {
                document.querySelectorAll(".modal-overlay").forEach(modal => modal.classList.add("hidden"));
            });
        });

        // Form submission inside modal
        document.getElementById("contact-form").addEventListener("submit", (e) => this.handleContactFormSubmit(e));

        // Delete Contact Confirmation listener
        document.getElementById("btn-confirm-delete").addEventListener("click", () => this.handleConfirmDelete());

        // --- Tools Modal (Import/Export) ---
        const btnTools = document.getElementById("btn-open-tools");
        btnTools.addEventListener("click", () => {
            document.getElementById("import-result-box").classList.add("hidden");
            document.getElementById("tools-modal").classList.remove("hidden");
        });

        document.getElementById("btn-export-json").addEventListener("click", () => this.exportContactsData("json"));
        document.getElementById("btn-export-csv").addEventListener("click", () => this.exportContactsData("csv"));
    },

    // --- Core Loading Methods ---
    loadDashboard() {
        this.fetchContacts();
        this.fetchTags();
    },

    async fetchContacts() {
        const loading = document.getElementById("contacts-loading");
        const grid = document.getElementById("contacts-grid");
        const empty = document.getElementById("contacts-empty");
        
        loading.classList.remove("hidden");
        grid.classList.add("hidden");
        empty.classList.add("hidden");

        try {
            // Determine API Endpoint based on whether we are searching or listing
            let url = "/api/contacts";
            const sortVal = document.getElementById("sort-select").value;
            const [sortBy, order] = sortVal.split("_");
            
            const params = new URLSearchParams();
            params.append("sort_by", sortBy);
            params.append("order", order);

            if (this.currentFilter === "favorites") {
                params.append("favorite", "true");
            } else if (this.currentFilter.startsWith("tag:")) {
                const tagName = this.currentFilter.replace("tag:", "");
                params.append("tag", tagName);
            }

            if (this.activeQuery) {
                // If query is present, call the Trie/Inverted index search route
                url = `/api/contacts/search?q=${encodeURIComponent(this.activeQuery)}`;
            } else {
                url = `${url}?${params.toString()}`;
            }

            const data = await API.get(url);
            this.contacts = data || [];
            
            this.renderContactsList();
        } catch (error) {
            showToast("Failed to fetch contacts", "error");
        } finally {
            loading.classList.add("hidden");
        }
    },

    async fetchTags() {
        try {
            const tags = await API.get("/api/contacts/tags");
            this.renderSidebarTags(tags || []);
        } catch (error) {
            console.error("Failed to load categories", error);
        }
    },

    setFilter(filterType, label = null) {
        this.currentFilter = filterType;
        
        // Update navigation UI links active states
        document.getElementById("nav-all").classList.remove("active");
        document.getElementById("nav-favorites").classList.remove("active");
        document.querySelectorAll("#sidebar-tags .tag-nav-item").forEach(item => item.classList.remove("active"));

        let filterTitle = "All Contacts";
        if (filterType === "all") {
            document.getElementById("nav-all").classList.add("active");
        } else if (filterType === "favorites") {
            document.getElementById("nav-favorites").classList.add("active");
            filterTitle = "Favorites";
        } else if (filterType.startsWith("tag:")) {
            const tagName = filterType.replace("tag:", "");
            filterTitle = label || `Category: ${tagName}`;
            // Find sidebar element
            const sidebarTagElement = document.getElementById(`tag-item-${tagName}`);
            if (sidebarTagElement) sidebarTagElement.classList.add("active");
        }

        document.getElementById("filter-title").textContent = filterTitle;
        
        // Reset query on sidebar navigation clicks to prevent conflicting states
        document.getElementById("search-input").value = "";
        document.getElementById("search-clear").classList.add("hidden");
        this.activeQuery = "";
        this.closeSuggestions();

        this.fetchContacts();
    },

    // --- Autocomplete Suggestions Fetch ---
    async fetchAutocompleteSuggestions(prefix) {
        if (!prefix.trim()) {
            this.closeSuggestions();
            return;
        }

        try {
            const data = await API.get(`/api/contacts/suggestions?q=${encodeURIComponent(prefix)}`);
            if (data && data.suggestions && data.suggestions.length > 0) {
                this.renderSuggestions(data.suggestions, prefix);
            } else {
                this.closeSuggestions();
            }
        } catch (error) {
            console.error("Suggestions fetch error:", error);
        }
    },

    renderSuggestions(suggestions, prefix) {
        const dropdown = document.getElementById("search-suggestions");
        dropdown.innerHTML = "";
        
        suggestions.forEach(item => {
            const div = document.createElement("div");
            div.className = "suggestion-item";
            
            // Highlight the matching prefix
            const highlightedText = item.startsWith(prefix.toLowerCase())
                ? `<b>${item.substring(0, prefix.length)}</b>${item.substring(prefix.length)}`
                : item;
                
            div.innerHTML = `
                <i data-lucide="history" class="suggestion-icon"></i>
                <span>${highlightedText}</span>
            `;
            
            div.addEventListener("click", () => {
                document.getElementById("search-input").value = item;
                this.activeQuery = item;
                this.closeSuggestions();
                this.fetchContacts();
            });
            
            dropdown.appendChild(div);
        });

        dropdown.classList.remove("hidden");
        if (window.lucide) window.lucide.createIcons();
    },

    closeSuggestions() {
        document.getElementById("search-suggestions").classList.add("hidden");
    },

    // --- Rendering Elements ---
    getAvatarGradient(name) {
        const colors = [
            ["#6366f1", "#a855f7"], // Indigo-Purple
            ["#3b82f6", "#06b6d4"], // Blue-Cyan
            ["#10b981", "#059669"], // Emerald
            ["#f59e0b", "#d97706"], // Amber
            ["#ec4899", "#f43f5e"], // Pink-Rose
            ["#84cc16", "#10b981"]  // Lime-Emerald
        ];
        let hash = 0;
        for (let i = 0; i < name.length; i++) {
            hash = name.charCodeAt(i) + ((hash << 5) - hash);
        }
        const index = Math.abs(hash) % colors.length;
        const [c1, c2] = colors[index];
        return `linear-gradient(135deg, ${c1} 0%, ${c2} 100%)`;
    },

    renderContactsList() {
        const grid = document.getElementById("contacts-grid");
        const empty = document.getElementById("contacts-empty");
        const countBadge = document.getElementById("contact-count-badge");
        
        countBadge.textContent = this.contacts.length;
        grid.innerHTML = "";

        if (this.contacts.length === 0) {
            grid.classList.add("hidden");
            empty.classList.remove("hidden");
            
            if (this.activeQuery) {
                document.getElementById("empty-state-text").textContent = "We couldn't find any results matching your search terms. Try verifying spelling or search for categories.";
                document.getElementById("btn-empty-add").classList.add("hidden");
            } else {
                document.getElementById("empty-state-text").textContent = "Get started by creating a new contact or importing from JSON/CSV files.";
                document.getElementById("btn-empty-add").classList.remove("hidden");
            }
            return;
        }

        grid.classList.remove("hidden");
        empty.classList.add("hidden");

        this.contacts.forEach(contact => {
            const card = document.createElement("div");
            card.className = "contact-card glass";
            card.id = `contact-card-${contact.id}`;
            
            // Build tag chips HTML
            let tagsHTML = "";
            if (contact.tags) {
                const tagList = contact.tags.split(",").map(t => t.trim()).filter(Boolean);
                tagList.forEach(t => {
                    tagsHTML += `<span class="contact-tag">${t}</span>`;
                });
            }

            const avatarLetter = contact.name.charAt(0).toUpperCase();
            const avatarGrad = this.getAvatarGradient(contact.name);

            card.innerHTML = `
                <div class="card-header">
                    <div class="card-avatar" style="background: ${avatarGrad}">${avatarLetter}</div>
                    <div class="card-title-area">
                        <div class="contact-name-row">
                            <span class="contact-name" title="${contact.name}">${contact.name}</span>
                            <button class="btn-star ${contact.is_favorite ? 'active' : ''}" data-id="${contact.id}" title="Toggle Favorite">
                                <i data-lucide="star"></i>
                            </button>
                        </div>
                        <span class="contact-company">${contact.company || "No Company"}</span>
                    </div>
                </div>
                
                <div class="card-body">
                    <div class="info-item">
                        <i data-lucide="phone"></i>
                        <span>${contact.phone}</span>
                    </div>
                    ${contact.email ? `
                    <div class="info-item">
                        <i data-lucide="mail"></i>
                        <a href="mailto:${contact.email}" title="Email contact">${contact.email}</a>
                    </div>` : ''}
                    ${contact.address ? `
                    <div class="info-item">
                        <i data-lucide="map-pin"></i>
                        <span title="${contact.address}">${contact.address}</span>
                    </div>` : ''}
                    
                    <div class="card-tags">${tagsHTML}</div>
                </div>
                
                <div class="card-actions">
                    <button class="card-action-btn edit" data-id="${contact.id}" title="Edit Profile">
                        <i data-lucide="pencil"></i>
                    </button>
                    <button class="card-action-btn delete" data-id="${contact.id}" title="Delete Profile">
                        <i data-lucide="trash"></i>
                    </button>
                </div>
            `;

            // Bind actions using event delegation inside card to avoid global handlers
            card.querySelector(".btn-star").addEventListener("click", (e) => {
                e.stopPropagation();
                this.toggleFavorite(contact.id);
            });
            
            card.querySelector(".edit").addEventListener("click", (e) => {
                e.stopPropagation();
                // Find contact details from our state array
                const target = this.contacts.find(c => c.id === contact.id);
                if (target) {
                    // Populate modal fields and open edit
                    this.openEditContactModal(target);
                }
            });

            card.querySelector(".delete").addEventListener("click", (e) => {
                e.stopPropagation();
                this.openDeleteConfirmationModal(contact.id, contact.name);
            });

            grid.appendChild(card);
        });

        if (window.lucide) window.lucide.createIcons();
    },

    renderSidebarTags(tags) {
        const container = document.getElementById("sidebar-tags");
        container.innerHTML = "";
        
        if (tags.length === 0) {
            container.innerHTML = `<li style="padding: 0 16px; font-size: 0.82rem; color: var(--text-muted);">No categories created</li>`;
            return;
        }

        tags.forEach(tag => {
            const li = document.createElement("li");
            const isActive = this.currentFilter === `tag:${tag}`;
            
            li.innerHTML = `
                <a href="#" class="tag-nav-item ${isActive ? 'active' : ''}" id="tag-item-${tag}">
                    <span class="tag-label"># ${tag}</span>
                </a>
            `;
            
            li.querySelector("a").addEventListener("click", (e) => {
                e.preventDefault();
                this.setFilter(`tag:${tag}`, `# ${tag}`);
            });
            
            container.appendChild(li);
        });
    },

    openEditContactModal(contact) {
        // Re-use modal open logic
        const modal = document.getElementById("contact-modal");
        
        document.getElementById("modal-title").textContent = "Edit Contact";
        document.getElementById("contact-id").value = contact.id;
        document.getElementById("contact-name").value = contact.name;
        document.getElementById("contact-phone").value = contact.phone;
        document.getElementById("contact-email").value = contact.email || "";
        document.getElementById("contact-company").value = contact.company || "";
        document.getElementById("contact-address").value = contact.address || "";
        document.getElementById("contact-tags").value = contact.tags || "";
        document.getElementById("contact-is-favorite").checked = contact.is_favorite;
        
        document.getElementById("btn-save-contact").textContent = "Update Contact";
        
        modal.classList.remove("hidden");
        document.getElementById("contact-name").focus();
        if (window.lucide) window.lucide.createIcons();
    },

    openDeleteConfirmationModal(id, name) {
        const modal = document.getElementById("delete-modal");
        document.getElementById("delete-contact-name").textContent = name;
        this.contactIdToDelete = id;
        modal.classList.remove("hidden");
    },

    // --- Action Callers ---
    async toggleFavorite(id) {
        try {
            const updated = await API.post(`/api/contacts/${id}/favorite`);
            if (updated) {
                // Update favorite state locally to keep UI response instant
                const idx = this.contacts.findIndex(c => c.id === id);
                if (idx !== -1) {
                    this.contacts[idx].is_favorite = updated.is_favorite;
                }
                
                // If we are currently inside Favorites navigation view, we fetch list again
                if (this.currentFilter === "favorites") {
                    this.fetchContacts();
                } else {
                    // Update star icon instantly in the UI
                    const starBtn = document.querySelector(`#contact-card-${id} .btn-star`);
                    if (starBtn) {
                        if (updated.is_favorite) {
                            starBtn.classList.add("active");
                        } else {
                            starBtn.classList.remove("active");
                        }
                    }
                }
                showToast(`${updated.name} ${updated.is_favorite ? 'added to' : 'removed from'} favorites`, "success");
            }
        } catch (error) {
            showToast("Failed to toggle favorite status", "error");
        }
    },

    async handleContactFormSubmit(e) {
        e.preventDefault();
        
        const id = document.getElementById("contact-id").value;
        const name = document.getElementById("contact-name").value.trim();
        const phone = document.getElementById("contact-phone").value.trim();
        const email = document.getElementById("contact-email").value.trim() || null;
        const company = document.getElementById("contact-company").value.trim() || null;
        const address = document.getElementById("contact-address").value.trim() || null;
        const tags = document.getElementById("contact-tags").value.trim() || null;
        const is_favorite = document.getElementById("contact-is-favorite").checked;

        const payload = { name, phone, email, company, address, tags, is_favorite };

        try {
            let data;
            if (id) {
                // Edit Contact
                data = await API.put(`/api/contacts/${id}`, payload);
                showToast("Contact updated successfully", "success");
            } else {
                // Add New Contact
                data = await API.post("/api/contacts", payload);
                showToast("Contact added successfully", "success");
            }

            if (data) {
                // Close modal and reload dashboard
                document.getElementById("contact-modal").classList.add("hidden");
                this.loadDashboard();
            }
        } catch (error) {
            showToast(error.message || "Failed to save contact.", "error");
        }
    },

    async handleConfirmDelete() {
        const id = this.contactIdToDelete;
        if (!id) return;

        try {
            const res = await API.delete(`/api/contacts/${id}`);
            if (res) {
                showToast("Contact deleted successfully", "success");
                document.getElementById("delete-modal").classList.add("hidden");
                this.loadDashboard();
            }
        } catch (error) {
            showToast("Failed to delete contact", "error");
        } finally {
            this.contactIdToDelete = null;
        }
    },

    // --- Import / Export System ---
    async exportContactsData(format) {
        try {
            const response = await API.get(`/api/contacts/export?format=${format}`);
            if (response) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.style.display = "none";
                a.href = url;
                a.download = `contacts_export.${format}`;
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
                showToast(`Downloaded contacts backup in ${format.toUpperCase()}`, "success");
            }
        } catch (error) {
            showToast("Export failed", "error");
        }
    },

    setupImportDragAndDrop() {
        const dropzone = document.getElementById("import-dropzone");
        const fileInput = document.getElementById("import-file-input");
        
        dropzone.addEventListener("click", () => {
            fileInput.click();
        });
        
        fileInput.addEventListener("change", () => {
            if (fileInput.files.length > 0) {
                this.uploadImportFile(fileInput.files[0]);
            }
        });

        // Drag events
        dropzone.addEventListener("dragover", (e) => {
            e.preventDefault();
            dropzone.classList.add("dragover");
        });

        dropzone.addEventListener("dragleave", () => {
            dropzone.classList.remove("dragover");
        });

        dropzone.addEventListener("drop", (e) => {
            e.preventDefault();
            dropzone.classList.remove("dragover");
            if (e.dataTransfer.files.length > 0) {
                this.uploadImportFile(e.dataTransfer.files[0]);
            }
        });
    },

    async uploadImportFile(file) {
        const resultBox = document.getElementById("import-result-box");
        const statusTitle = document.getElementById("import-status-title");
        const statSuccess = document.getElementById("import-stat-success");
        const statError = document.getElementById("import-stat-error");
        const errorLog = document.getElementById("import-errors");

        resultBox.classList.remove("hidden");
        statusTitle.textContent = "Processing and indexing file...";
        statSuccess.textContent = "0";
        statError.textContent = "0";
        errorLog.innerHTML = "";

        const formData = new FormData();
        formData.append("file", file);

        try {
            const res = await API.post("/api/contacts/import", formData, true);
            if (res) {
                statusTitle.textContent = "Import Completed!";
                statSuccess.textContent = res.success_count;
                statError.textContent = res.error_count;

                if (res.errors && res.errors.length > 0) {
                    res.errors.forEach(err => {
                        const errDiv = document.createElement("div");
                        errDiv.textContent = err;
                        errorLog.appendChild(errDiv);
                    });
                } else {
                    errorLog.innerHTML = '<div style="color: var(--success)">All rows matched validations and were indexed perfectly!</div>';
                }

                if (res.success_count > 0) {
                    showToast(`Successfully imported ${res.success_count} contacts!`, "success");
                    this.loadDashboard();
                } else {
                    showToast("Import failed. See logs for details.", "error");
                }
            }
        } catch (error) {
            statusTitle.textContent = "Import Failed";
            errorLog.innerHTML = `<div style="color: var(--danger)">Error: ${error.message || "Unknown error during parsing."}</div>`;
            showToast("File import failed", "error");
        }
    }
};

// Bind App hook inside global namespace
window.App = App;
window.App.init();
