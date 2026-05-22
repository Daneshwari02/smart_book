// API wrapper to communicate with backend
const API = {
    async request(url, options = {}) {
        const token = localStorage.getItem("phonebook_token");
        
        options.headers = options.headers || {};
        if (token) {
            options.headers["Authorization"] = `Bearer ${token}`;
        }
        
        try {
            const response = await fetch(url, options);
            
            // Handle unauthorized status
            if (response.status === 401) {
                localStorage.removeItem("phonebook_token");
                localStorage.removeItem("phonebook_username");
                
                // Switch back to login page
                if (typeof Auth !== 'undefined') {
                    Auth.showAuthScreen();
                    showToast("Your session has expired. Please sign in again.", "warning");
                }
                return null;
            }
            
            const contentType = response.headers.get("content-type");
            
            // Handle file stream responses (CSV/JSON download)
            if (response.ok && contentType && (contentType.includes("text/csv") || contentType.includes("application/octet-stream"))) {
                return response;
            }
            
            if (contentType && contentType.includes("application/json")) {
                const data = await response.json();
                if (!response.ok) {
                    throw new Error(data.detail || "Request failed");
                }
                return data;
            }
            
            if (response.ok) {
                return response;
            }
            
            throw new Error(`Server returned error code: ${response.status}`);
        } catch (error) {
            console.error("API Request Error:", error);
            throw error;
        }
    },
    
    get(url) {
        return this.request(url, { method: "GET" });
    },
    
    post(url, body, isFormData = false) {
        const options = { method: "POST" };
        if (isFormData) {
            options.body = body; // let browser set content-type for multipart upload
        } else {
            options.headers = { "Content-Type": "application/json" };
            options.body = JSON.stringify(body);
        }
        return this.request(url, options);
    },
    
    put(url, body) {
        return this.request(url, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body)
        });
    },
    
    delete(url) {
        return this.request(url, { method: "DELETE" });
    }
};

// Custom premium Toast notification system
function showToast(message, type = "info") {
    const container = document.getElementById("toast-container");
    if (!container) return;
    
    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    
    let iconName = "info";
    if (type === "success") iconName = "check-circle-2";
    if (type === "error") iconName = "alert-circle";
    if (type === "warning") iconName = "alert-triangle";
    
    toast.innerHTML = `
        <i data-lucide="${iconName}" class="toast-icon"></i>
        <div class="toast-message">${message}</div>
    `;
    
    container.appendChild(toast);
    
    // Initialize icons for the newly appended toast
    if (window.lucide) {
        window.lucide.createIcons();
    }
    
    // Fade out and remove toast
    setTimeout(() => {
        toast.classList.add("fade-out");
        toast.addEventListener("animationend", () => {
            toast.remove();
        });
    }, 4500);
}
