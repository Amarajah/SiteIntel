'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { useAuth } from '@/lib/contexts/AuthContext';

export default function RegisterPage() {
  const router = useRouter();
  const { register, isAuthenticated, isLoading: authLoading } = useAuth();

  const [formData, setFormData] = useState({
    username: '', email: '', password: '', confirmPassword: '', first_name: '', last_name: '', website: '',
  });
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (!authLoading && isAuthenticated) router.push('/dashboard');
  }, [isAuthenticated, authLoading, router]);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
  };

  const validateForm = (): string | null => {
    if (!formData.username.trim()) return 'Username is required';
    if (formData.username.length < 3) return 'Username must be at least 3 characters';
    if (!formData.email.trim()) return 'Email is required';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) return 'Please enter a valid email address';
    if (!formData.password) return 'Password is required';
    if (formData.password.length < 8) return 'Password must be at least 8 characters';
    if (formData.password !== formData.confirmPassword) return 'Passwords do not match';
    return null;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    const validationError = validateForm();
    if (validationError) { setError(validationError); return; }
    setIsLoading(true);
    try {
      const result = await register({
        username: formData.username,
        email: formData.email,
        password: formData.password,
        password2: formData.confirmPassword,
        first_name: formData.first_name || undefined,
        last_name: formData.last_name || undefined,
        website: formData.website,
      });
      if (result.success) {
        router.push('/login?registered=true');
      } else {
        setError(result.error || 'Registration failed. Please try again.');
      }
    } catch {
      setError('An unexpected error occurred. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  if (authLoading) return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="spinner border-midnight"></div>
    </div>
  );

  if (isAuthenticated) return null;

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 px-4 py-12">
      <div className="w-full max-w-md">

        {/* Header */}
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-midnight mb-2">SiteIntel</h1>
          <p className="text-gray-600">Create your account</p>
        </div>

        {/* Register Card — slightly darker background */}
        <div className="card rounded-2xl p-10" style={{ backgroundColor: '#f3f4f6' }}>
          <form onSubmit={handleSubmit} className="space-y-6 px-2">

            {error && (
              <div className="bg-red-50 border border-red-400 text-red-600 font-medium px-4 py-3 rounded-lg text-sm">
                {error}
              </div>
            )}

            {[
              { id: 'username', label: 'Username *', type: 'text', placeholder: 'Choose a username', autoComplete: 'username' },
              { id: 'email', label: 'Email *', type: 'email', placeholder: 'you@example.com', autoComplete: 'email' },
              { id: 'first_name', label: 'First Name', type: 'text', placeholder: 'John', autoComplete: 'given-name' },
              { id: 'last_name', label: 'Last Name', type: 'text', placeholder: 'Doe', autoComplete: 'family-name' },
              { id: 'password', label: 'Password *', type: 'password', placeholder: 'At least 8 characters', autoComplete: 'new-password' },
              { id: 'confirmPassword', label: 'Confirm Password *', type: 'password', placeholder: 'Re-enter your password', autoComplete: 'new-password' },
            ].map((field) => (
              <div key={field.id} className="flex flex-col gap-1">
                <label htmlFor={field.id} className="text-sm font-medium text-gray-700">
                  {field.label}
                </label>
                <input
                  id={field.id}
                  type={field.type}
                  name={field.id}
                  value={formData[field.id as keyof typeof formData]}
                  onChange={handleChange}
                  className="input w-full"
                  placeholder={field.placeholder}
                  disabled={isLoading}
                  autoComplete={field.autoComplete}
                />
              </div>
            ))}

            {/* Honeypot field - hidden from humans, visible to bots */}
            <input
              type="text"
              name="website"
              value={formData.website}
              onChange={handleChange}
              tabIndex={-1}
              autoComplete="off"
              style={{
                position: 'absolute',
                left: '-9999px',
                top: '-9999px',
                width: '1px',
                height: '1px',
              }}
              aria-hidden="false"
            />

            <button
              type="submit"
              disabled={isLoading}
              className="w-full flex items-center justify-center btn btn-primary px-6 py-2 transition-all duration-200
                bg-(--navy-blue) text-white border-2 border-(--navy-blue)
                rounded-full hover:bg-transparent hover:text-(--navy-blue) hover:scale-105"
            >
              {isLoading ? <><span className="spinner mr-2"></span>Creating account...</> : 'Create Account'}
            </button>

          </form>

          <div className="mt-6 text-center text-sm text-gray-600">
            Already have an account?{' '}
            <Link href="/login" className="link text-navy-blue font-medium">Sign in here</Link>
          </div>
        </div>

        <p className="mt-8 text-center text-xs text-gray-500">
          By creating an account, you agree to our Terms of Service and Privacy Policy
        </p>
      </div>
    </div>
  );
}