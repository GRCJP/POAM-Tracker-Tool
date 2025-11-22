# FEC POA&M Management System - Login Credentials

## Default User Accounts

### Administrator Account
- **Username**: `admin`
- **Password**: `FEC2025!Admin`
- **Access Level**: Full access to all features

### Analyst Account
- **Username**: `analyst`
- **Password**: `FEC2025!Analyst`
- **Access Level**: Full access to all features

### Viewer Account
- **Username**: `viewer`
- **Password**: `FEC2025!Viewer`
- **Access Level**: Full access to all features

---

## ⚠️ IMPORTANT SECURITY NOTES

### For Development/Testing:
- These are **default credentials** for local development and testing
- Use these credentials when running the application locally

### For Production Deployment:

**YOU MUST CHANGE THESE CREDENTIALS BEFORE DEPLOYING TO AWS!**

#### Option 1: Environment Variables (Recommended)
```bash
# Set in your deployment environment
export FEC_ADMIN_PASSWORD="YourSecurePassword123!"
export FEC_ANALYST_PASSWORD="YourSecurePassword456!"
export FEC_VIEWER_PASSWORD="YourSecurePassword789!"
```

#### Option 2: Update webapp/app.py
```python
# In webapp/app.py, update the USERS dictionary:
USERS = {
    'admin': os.environ.get('FEC_ADMIN_PASSWORD', 'CHANGE_THIS_PASSWORD'),
    'analyst': os.environ.get('FEC_ANALYST_PASSWORD', 'CHANGE_THIS_PASSWORD'),
    'viewer': os.environ.get('FEC_VIEWER_PASSWORD', 'CHANGE_THIS_PASSWORD')
}
```

#### Option 3: Use a Database (Production Recommended)
For production use, implement proper authentication with:
- Database-backed user management
- Password hashing (bcrypt, argon2)
- Multi-factor authentication (MFA)
- LDAP/Active Directory integration
- OAuth 2.0 / SAML

---

## Session Security

### Current Configuration:
- **Session Lifetime**: 8 hours
- **Session Type**: Server-side (Flask sessions)
- **Secret Key**: Auto-generated (changes on restart)

### For Production:
Set a permanent secret key:
```bash
export SECRET_KEY="your-very-long-random-secret-key-here"
```

Generate a secure secret key:
```python
import secrets
print(secrets.token_hex(32))
```

---

## Password Requirements (Recommended for Production)

When changing passwords, follow these guidelines:
- Minimum 12 characters
- Mix of uppercase and lowercase letters
- At least one number
- At least one special character
- Not a common password or dictionary word

---

## Access Control

### Current Implementation:
- All authenticated users have full access
- Session-based authentication
- Login required for all features

### Future Enhancements:
- Role-based access control (RBAC)
- Audit logging
- Password expiration
- Account lockout after failed attempts
- IP whitelisting

---

## Testing the Login

1. **Start the application**:
   ```bash
   python3 webapp/app.py
   ```

2. **Access the login page**:
   ```
   http://localhost:5001/login
   ```

3. **Login with any account**:
   - Username: `admin`
   - Password: `FEC2025!Admin`

4. **You'll be redirected to the main application**

---

## Troubleshooting

### "Invalid username or password"
- Check that you're using the exact credentials (case-sensitive)
- Verify the USERS dictionary in `webapp/app.py`

### Session expires immediately
- Check that SECRET_KEY is set
- Verify session configuration in `webapp/app.py`

### Can't access after login
- Check browser console for errors
- Verify all API routes have `@login_required` decorator

---

**Remember**: These credentials are for **DEVELOPMENT ONLY**. Always use secure, unique passwords in production!
