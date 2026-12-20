import { computed, createApp, reactive, ref } from "./vendor/vue.esm-browser.prod.js";

const API_BASE = "";

const USERNAME_REGEX = /^[a-zA-Z0-9_.-]+$/;
const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

createApp({
  setup() {
    const cardRef = ref(null);
    const activeMode = ref("register");
    const focusedField = ref(null);
    const isSubmitting = ref(false);
    const showPassword = ref(false);
    const showConfirmPassword = ref(false);
    const showLoginPassword = ref(false);
    const serverError = ref("");
    const authResult = ref(null);
    const authResultMode = ref("register");

    const spotlight = reactive({
      x: 50,
      y: -20,
      visible: false,
    });

    const form = reactive({
      username: "",
      email: "",
      password: "",
      confirm_password: "",
    });

    const loginForm = reactive({
      identifier: "",
      password: "",
    });

    const touched = reactive({
      username: false,
      email: false,
      password: false,
      confirm_password: false,
    });

    const loginTouched = reactive({
      identifier: false,
      password: false,
    });

    const serverFieldErrors = reactive({
      username: "",
      email: "",
      password: "",
      confirm_password: "",
    });

    const availability = reactive({
      username: { status: "idle", text: "" },
      email: { status: "idle", text: "" },
    });

    const timers = {
      username: null,
      email: null,
    };

    const cardSpotlightStyle = computed(() => ({
      "--mouse-x": `${spotlight.x}px`,
      "--mouse-y": `${spotlight.y}px`,
      "--spotlight-opacity": spotlight.visible ? "1" : "0",
    }));

    const handleCardMouseMove = (event) => {
      if (!cardRef.value) return;
      const rect = cardRef.value.getBoundingClientRect();
      spotlight.x = event.clientX - rect.left;
      spotlight.y = event.clientY - rect.top;
      spotlight.visible = true;
    };

    const handleCardMouseLeave = () => {
      spotlight.visible = false;
    };

    const passwordRules = computed(() => {
      const val = form.password;
      return [
        { key: "len", met: val.length >= 8 },
        { key: "upper", met: /[A-Z]/.test(val) },
        { key: "lower", met: /[a-z]/.test(val) },
        { key: "digit", met: /\d/.test(val) },
        { key: "special", met: /[^a-zA-Z0-9]/.test(val) },
      ];
    });

    const passwordStrength = computed(() => {
      const val = form.password;
      if (!val) {
        return { score: 0, level: "weak", label: "" };
      }

      const metCount = passwordRules.value.filter((r) => r.met).length;
      if (metCount <= 2) return { score: 1, level: "weak", label: "Слабый" };
      if (metCount === 3) return { score: 2, level: "fair", label: "Средний" };
      if (metCount === 4) return { score: 3, level: "good", label: "Хороший" };
      return { score: 4, level: "strong", label: "Надёжный" };
    });

    const validateField = (field) => {
      const value = form[field];

      if (field === "username") {
        if (!value) return "Введите имя пользователя.";
        if (value.length < 3) return "Минимум 3 символа.";
        if (value.length > 32) return "Максимум 32 символа.";
        if (!USERNAME_REGEX.test(value)) {
          return "Допустимы только латинские буквы, цифры, '_', '.' и '-'.";
        }
        if (/^[._-]|[._-]$/.test(value)) {
          return "Имя должно начинаться и заканчиваться буквой или цифрой.";
        }
        return "";
      }

      if (field === "email") {
        if (!value) return "Введите адрес электронной почты.";
        if (!EMAIL_REGEX.test(value)) return "Введите корректный email.";
        return "";
      }

      if (field === "password") {
        if (!value) return "Введите пароль.";
        if (value.length < 8) return "Минимум 8 символов.";
        if (value.length > 128) return "Максимум 128 символов.";
        if (!/[a-z]/.test(value)) return "Добавьте хотя бы одну строчную букву.";
        if (!/[A-Z]/.test(value)) return "Добавьте хотя бы одну заглавную букву.";
        if (!/\d/.test(value)) return "Добавьте хотя бы одну цифру.";
        if (!/[^a-zA-Z0-9]/.test(value)) return "Добавьте хотя бы один спецсимвол.";
        return "";
      }

      if (field === "confirm_password") {
        if (!value) return "Повторите пароль.";
        if (value !== form.password) return "Пароли не совпадают.";
        return "";
      }

      return "";
    };

    const clientErrors = computed(() => ({
      username: validateField("username"),
      email: validateField("email"),
      password: validateField("password"),
      confirm_password: validateField("confirm_password"),
    }));

    const loginErrors = computed(() => ({
      identifier: loginForm.identifier ? "" : "Введите имя пользователя или email.",
      password: loginForm.password ? "" : "Введите пароль.",
    }));

    const activeError = (field) => {
      return serverFieldErrors[field] || clientErrors.value[field];
    };

    const shouldShowError = (field) => {
      if (serverFieldErrors[field]) return true;
      return touched[field] && Boolean(clientErrors.value[field]);
    };

    const isFieldValid = (field) => {
      if (!form[field]) return false;
      if (activeError(field)) return false;
      if (field === "username" && availability.username.status === "taken") return false;
      if (field === "email" && availability.email.status === "taken") return false;
      return true;
    };

    const clearServerError = (field) => {
      serverFieldErrors[field] = "";
      serverError.value = "";
    };

    const handleBlur = (field) => {
      focusedField.value = null;
      touched[field] = true;
    };

    const handleLoginBlur = (field) => {
      focusedField.value = null;
      loginTouched[field] = true;
    };

    const switchMode = (mode) => {
      if (activeMode.value === mode) return;
      activeMode.value = mode;
      serverError.value = "";
      focusedField.value = null;
    };

    const checkAvailability = (field, rawValue) => {
      clearTimeout(timers[field]);
      const value = rawValue.trim();

      if (!value || validateField(field)) {
        availability[field] = { status: "idle", text: "" };
        return;
      }

      availability[field] = { status: "checking", text: "Проверка..." };

      timers[field] = setTimeout(async () => {
        try {
          const query = new URLSearchParams({ [field]: value }).toString();
          const res = await fetch(`${API_BASE}/api/auth/check-availability?${query}`);
          if (!res.ok) {
            availability[field] = { status: "idle", text: "" };
            return;
          }

          const data = await res.json();
          if (form[field].trim() !== value) return;

          if (data.available) {
            availability[field] = { status: "available", text: "Свободно" };
          } else {
            availability[field] = { status: "taken", text: "Занято" };
            serverFieldErrors[field] = data.message;
          }
        } catch {
          availability[field] = { status: "idle", text: "" };
        }
      }, 380);
    };

    const handleUsernameInput = () => {
      clearServerError("username");
      checkAvailability("username", form.username);
    };

    const handleEmailInput = () => {
      clearServerError("email");
      checkAvailability("email", form.email);
    };

    const handleSubmit = async () => {
      Object.keys(touched).forEach((key) => {
        touched[key] = true;
      });
      serverError.value = "";

      const hasClientErrors = Object.values(clientErrors.value).some(Boolean);
      if (hasClientErrors) {
        return;
      }

      isSubmitting.value = true;
      try {
        const response = await fetch(`${API_BASE}/api/auth/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            username: form.username,
            email: form.email,
            password: form.password,
            confirm_password: form.confirm_password,
          }),
        });

        const data = await response.json();

        if (!response.ok) {
          if (data.errors && typeof data.errors === "object") {
            Object.entries(data.errors).forEach(([field, msg]) => {
              if (field in serverFieldErrors) {
                serverFieldErrors[field] = msg;
              }
            });
          }
          serverError.value = data.detail || "Не удалось завершить регистрацию.";
          return;
        }

        authResultMode.value = "register";
        authResult.value = data;
      } catch {
        serverError.value = "Ошибка соединения с сервером. Попробуйте ещё раз.";
      } finally {
        isSubmitting.value = false;
      }
    };

    const handleLoginSubmit = async () => {
      loginTouched.identifier = true;
      loginTouched.password = true;
      serverError.value = "";

      if (loginErrors.value.identifier || loginErrors.value.password) {
        return;
      }

      isSubmitting.value = true;
      try {
        const response = await fetch(`${API_BASE}/api/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            identifier: loginForm.identifier,
            password: loginForm.password,
          }),
        });

        const data = await response.json();

        if (!response.ok) {
          serverError.value = data.detail || "Не удалось выполнить вход.";
          return;
        }

        authResultMode.value = "login";
        authResult.value = data;
      } catch {
        serverError.value = "Ошибка соединения с сервером. Попробуйте ещё раз.";
      } finally {
        isSubmitting.value = false;
      }
    };

    const resetForm = () => {
      form.username = "";
      form.email = "";
      form.password = "";
      form.confirm_password = "";
      loginForm.identifier = "";
      loginForm.password = "";
      Object.keys(touched).forEach((k) => {
        touched[k] = false;
        serverFieldErrors[k] = "";
      });
      loginTouched.identifier = false;
      loginTouched.password = false;
      availability.username = { status: "idle", text: "" };
      availability.email = { status: "idle", text: "" };
      serverError.value = "";
      showPassword.value = false;
      showConfirmPassword.value = false;
      showLoginPassword.value = false;
      authResult.value = null;
    };

    return {
      cardRef,
      activeMode,
      cardSpotlightStyle,
      handleCardMouseMove,
      handleCardMouseLeave,
      focusedField,
      form,
      loginForm,
      isSubmitting,
      showPassword,
      showConfirmPassword,
      showLoginPassword,
      serverError,
      authResult,
      authResultMode,
      availability,
      passwordStrength,
      loginTouched,
      loginErrors,
      shouldShowError,
      activeError,
      isFieldValid,
      clearServerError,
      handleBlur,
      handleLoginBlur,
      switchMode,
      handleUsernameInput,
      handleEmailInput,
      handleSubmit,
      handleLoginSubmit,
      resetForm,
    };
  },
}).mount("#app");
