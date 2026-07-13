
// setting up firebase with our website
const firebaseApp = firebase.initializeApp({
   apiKey: "AIzaSyDj5O7dnwRoKWCFCc8FhG_7tQ-cWZGlyoc",
  authDomain: "swapskills-84d7f.firebaseapp.com",
  projectId: "swapskills-84d7f",
  storageBucket: "swapskills-84d7f.firebasestorage.app",
  messagingSenderId: "982074680905",
  appId: "1:982074680905:web:34ea31707610bfce55c198",
  measurementId: "G-92V3Y7NYZN"
});
const db = firebaseApp.firestore();
const auth = firebaseApp.auth();



// Sign up function
// ------------------- SIGN UP -----------------------
const signUp = () => {
  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;

  firebase.auth().createUserWithEmailAndPassword(email, password)
    .then((result) => {
      const userId = result.user.uid;
      console.log("User signed up:", userId);

      // Optional: set session
      fetch('/set-session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: userId })
      }).then(() => {
        alert("Signup successful! Redirecting...");
        window.location.href = "/"; // to home
      });

    }).catch((error) => {
      if (error.code === 'auth/email-already-in-use') {
        alert("Email already in use. Try logging in.");
      } else {
        alert("Error: " + error.message);
      }
    });
};

const signIn = () => {
  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;

  firebase.auth().signInWithEmailAndPassword(email, password)
    .then((result) => {
      const userId = result.user.uid;
      console.log("Signed in:", userId);

      fetch('/set-session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: userId })
      }).then(() => {
        alert("Login successful!");
        window.location.href = "/";
      });
    })
    .catch((error) => {
      if (error.code === 'auth/user-not-found') {
        alert("No account found. Please sign up.");
      } else if (error.code === 'auth/wrong-password') {
        alert("Incorrect password.");
      } else {
        alert("Error: " + error.message);
      }
    });
};
