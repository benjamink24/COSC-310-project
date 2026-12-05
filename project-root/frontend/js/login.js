import { API_URL } from "./config.js";
import { saveSession } from "./session.js";

const loginForm = document.getElementById("login-form");
const registrationForm = document.getElementById("owner-register-form");
const customerRegistrationForm = document.getElementById("customer-register-form");
const driverRegistrationForm = document.getElementById("driver-register-form");
const status = document.getElementById("login-status");

function showForm(form) {
    loginForm.hidden = form !== loginForm;
    registrationForm.hidden = form !== registrationForm;
    customerRegistrationForm.hidden = form !== customerRegistrationForm;
    driverRegistrationForm.hidden = form !== driverRegistrationForm;
    status.textContent = "";
}

document
    .getElementById("show-registration")
    .addEventListener("click", () => {
        showForm(registrationForm);
    });

document
    .getElementById("show-customer-registration")
    .addEventListener("click", () => {
        showForm(customerRegistrationForm);
    });

document
    .getElementById("show-login")
    .addEventListener("click", () => {
        showForm(loginForm);
    });

document
    .getElementById("show-login-from-customer")
    .addEventListener("click", () => {
        showForm(loginForm);
    });

document
    .getElementById("show-driver-registration")
    .addEventListener("click", () => {
        showForm(driverRegistrationForm);
    });

document
    .getElementById("show-login-from-driver")
    .addEventListener("click", () => {
        showForm(loginForm);
    });

driverRegistrationForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(driverRegistrationForm);
    const submitButton = driverRegistrationForm.querySelector("button[type='submit']");
    const registration = {
        firstName: form.get("firstName").trim(),
        lastName: form.get("lastName").trim(),
        Address: form.get("Address").trim(),
        emailAddress: form.get("emailAddress").trim(),
        phoneNumber: form.get("phoneNumber").trim(),
        username: form.get("username").trim(),
        password: form.get("password")
    };
    submitButton.disabled = true;
    status.textContent = "Creating driver account...";
    try {
        const response = await fetch(`${API_URL}/driver/sign-up`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(registration)
        });
        const result = await response.json();
        if (!response.ok) {
            const detail = result.detail;
            throw new Error(
                Array.isArray(detail)
                    ? detail.map(issue => issue.msg).join(", ")
                    : detail || "Could not create driver account."
            );
        }
        document.getElementById("username").value = registration.username;
        driverRegistrationForm.reset();
        showForm(loginForm);
        status.textContent = "Driver account created. Sign in to continue.";
    } catch (error) {
        console.error("Driver registration failed:", error);
        status.textContent = error.message;
    } finally {
        submitButton.disabled = false;
    }
});

customerRegistrationForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(customerRegistrationForm);
    const submitButton = customerRegistrationForm.querySelector(
        "button[type='submit']"
    );
    const registration = {
        firstName: form.get("firstName").trim(),
        lastName: form.get("lastName").trim(),
        Address: form.get("Address").trim(),
        emailAddress: form.get("emailAddress").trim(),
        paymentMethod: form.get("paymentMethod"),
        phoneNumber: form.get("phoneNumber").trim(),
        username: form.get("username").trim(),
        password: form.get("password")
    };
    submitButton.disabled = true;
    status.textContent = "Creating account...";

    try {
        const response = await fetch(`${API_URL}/customer/sign-up`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(registration)
        });
        const result = await response.json();
        if (!response.ok) {
            const detail = result.detail;
            throw new Error(
                Array.isArray(detail)
                    ? detail.map(issue => issue.msg).join(", ")
                    : detail || "Could not create account."
            );
        }
        document.getElementById("username").value = registration.username;
        customerRegistrationForm.reset();
        showForm(loginForm);
        status.textContent = "Account created. Sign in to continue.";
    } catch (error) {
        console.error("Customer registration failed:", error);
        status.textContent = error.message;
    } finally {
        submitButton.disabled = false;
    }
});

registrationForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(registrationForm);
    const submitButton = registrationForm.querySelector(
        "button[type='submit']"
    );
    const registration = {
        firstName: form.get("firstName").trim(),
        lastName: form.get("lastName").trim(),
        Address: form.get("Address").trim(),
        emailAddress: form.get("emailAddress").trim(),
        phoneNumber: form.get("phoneNumber").trim(),
        username: form.get("username").trim(),
        password: form.get("password"),
        restaurant: {
            Name: form.get("restaurantName").trim(),
            Cuisine: form.get("cuisine").trim(),
            Address: form.get("restaurantAddress").trim(),
            Hours: form.get("hours").trim(),
            Photos: [],
            menu: []
        }
    };
    submitButton.disabled = true;
    status.textContent = "Creating account...";

    try {
        const response = await fetch(
            `${API_URL}/restaurant-owners/register`,
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(registration)
            }
        );
        const result = await response.json();
        if (!response.ok) {
            const detail = result.detail;
            throw new Error(
                Array.isArray(detail)
                    ? detail.map(issue => issue.msg).join(", ")
                    : detail || "Could not create account."
            );
        }
        document.getElementById("username").value = registration.username;
        registrationForm.reset();
        registrationForm.hidden = true;
        loginForm.hidden = false;
        status.textContent = "Account created. Sign in to continue.";
    } catch (error) {
        console.error("Registration failed:", error);
        status.textContent = error.message;
    } finally {
        submitButton.disabled = false;
    }
});

document
    .getElementById("login-form")
    .addEventListener("submit", async (event) => {
        event.preventDefault();

        const username = document
            .getElementById("username")
            .value
            .trim();
        const password = document.getElementById("password").value;
        const submitButton = event.currentTarget.querySelector(
            "button[type='submit']"
        );

        status.textContent = "Checking account...";
        submitButton.disabled = true;

        try {
            let session = null;

            const customerResponse = await fetch(
                `${API_URL}/customer/login`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({ username, password })
                }
            );

            if (customerResponse.ok) {
                session = await customerResponse.json();
            } else if (customerResponse.status !== 401) {
                throw new Error(
                    `Could not check customer account (HTTP ${customerResponse.status}).`
                );
            }

            if (!session) {
                const ownerResponse = await fetch(
                    `${API_URL}/restaurant-owners/login`,
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({ username, password })
                    }
                );

                if (ownerResponse.ok) {
                    session = await ownerResponse.json();
                } else if (ownerResponse.status !== 401) {
                    throw new Error(
                        `Could not check restaurant owner account (HTTP ${ownerResponse.status}).`
                    );
                }
            }

            if (!session) {
                const driverResponse = await fetch(
                    `${API_URL}/driver/login`,
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({ username, password })
                    }
                );

                if (driverResponse.ok) {
                    session = await driverResponse.json();
                } else if (driverResponse.status !== 401) {
                    throw new Error(
                        `Could not check driver account (HTTP ${driverResponse.status}).`
                    );
                }
            }

            if (!session) {
                status.textContent = "Incorrect username or password.";
                return;
            }

            saveSession(session);
            window.location.replace("index.html");
        } catch (error) {
            console.error("Sign-in failed:", error);
            status.textContent = error.message;
        } finally {
            submitButton.disabled = false;
        }
    });
