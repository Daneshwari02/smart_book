// Authentication Controller
const Auth = {
    isAuthenticated: false,
    currentUser: null,

    init() {
        this.setupTabs();
        this.setupForms();
        this.checkAuth();
        
        // Log out button listener
        document.getElementById("btn-logout").addEventListener("click", () => this.logout());
    },

    setupTabs() {
        const tabLogin = document.getElementById("tab-login");
        const tabSignup = document.getElementById("tab-signup");
        const loginForm = document.getElementById("login-form");
        const signupForm = document.getElementById("signup-form");

        tabLogin.addEventListener("click", () => {
            tabLogin.classList.add("active");
            tabSignup.classList.remove("active");
            loginForm.classList.add("active");
            signupForm.classList.remove("active");
        });

        tabSignup.addEventListener("click", () => {
            tabSignup.classList.add("active");
            tabLogin.classList.remove("active");
            signupForm.classList.add("active");
            loginForm.classList.remove("active");
        });
    },

    setupForms() {
        // Login Submission
        const loginForm = document.getElementById("login-form");
        loginForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const username = document.getElementById("login-username").value.trim();
            const password = document.getElementById("login-password").value;

            try {
                const data = await API.post("/api/auth/login", { username, password });
                if (data && data.token) {
                    localStorage.setItem("phonebook_token", data.token);
                    localStorage.setItem("phonebook_username", data.username);
                    showToast(`Welcome back, ${data.username}!`, "success");
                    this.checkAuth();
                    loginForm.reset();
                }
            } catch (error) {
                showToast(error.message || "Failed to sign in. Check credentials.", "error");
            }
        });

        // Signup Submission
        const signupForm = document.getElementById("signup-form");
        signupForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const username = document.getElementById("signup-username").value.trim();
            const password = document.getElementById("signup-password").value;
            const confirmPassword = document.getElementById("signup-confirm-password").value;

            if (password.length < 6) {
                showToast("Password must be at least 6 characters long.", "warning");
                return;
            }

            if (password !== confirmPassword) {
                showToast("Passwords do not match.", "warning");
                return;
            }

            try {
                const data = await API.post("/api/auth/signup", { username, password });
                if (data) {
                    showToast("Account created successfully! Please sign in.", "success");
                    // Auto switch to login tab
                    document.getElementById("tab-login").click();
                    signupForm.reset();
                    // Prefill username
                    document.getElementById("login-username").value = username;
                    document.getElementById("login-password").focus();
                }
            } catch (error) {
                showToast(error.message || "Registration failed.", "error");
            }
        });
    },

    async checkAuth() {
        const token = localStorage.getItem("phonebook_token");
        const username = localStorage.getItem("phonebook_username");

        if (token && username) {
            try {
                // Verify token with backend
                const user = await API.get("/api/auth/me");
                if (user) {
                    this.isAuthenticated = true;
                    this.currentUser = user;
                    this.showAppScreen(user);
                    return;
                }
            } catch (e) {
                console.error("Token verification failed:", e);
            }
        }
        
        // Fail or no token
        this.isAuthenticated = false;
        this.currentUser = null;
        this.showAuthScreen();
    },

    showAppScreen(user) {
        document.getElementById("auth-container").classList.add("hidden");
        document.getElementById("app-container").classList.remove("hidden");
        
        // Update user display name and avatar letter
        document.getElementById("user-display-name").textContent = user.username;
        document.getElementById("user-avatar").textContent = user.username.charAt(0).toUpperCase();
        
        // Trigger contacts app loading
        if (typeof App !== 'undefined') {
            App.loadDashboard();
        }
    },

    showAuthScreen() {
        document.getElementById("app-container").classList.add("hidden");
        document.getElementById("auth-container").classList.remove("hidden");
    },

    async logout() {
        try {
            await API.post("/api/auth/logout");
        } catch (e) {
            console.error("Logout request failed:", e);
        }
        
        localStorage.removeItem("phonebook_token");
        localStorage.removeItem("phonebook_username");
        this.isAuthenticated = false;
        this.currentUser = null;
        
        showToast("Logged out successfully.", "info");
        this.showAuthScreen();
    }
};

// Initialize auth check when DOM is ready
document.addEventListener("DOMContentLoaded", () => {
    Auth.init();
});
