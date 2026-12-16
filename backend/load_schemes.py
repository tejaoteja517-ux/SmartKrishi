"""Load the researched government schemes (data/schemes_seed.json) into Supabase.

Usage:  python load_schemes.py
Verified ones are answerable by the chatbot immediately; drafts (verified=false) wait for
an admin to complete and approve them in the Admin dashboard.
"""
from app.services.schemes import load_seed, load_seed_into_db

seed = load_seed()
n = load_seed_into_db()
print(f"stored {n} schemes ({sum(s['verified'] for s in seed)} verified, {sum(not s['verified'] for s in seed)} drafts)")
