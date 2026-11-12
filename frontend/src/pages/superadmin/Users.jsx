import React, { useState, useEffect } from 'react';
import {
  Users as UsersIcon, UserPlus, Search, Filter, Shield, ShieldAlert,
  Key, Power, RefreshCw, CheckCircle2, AlertCircle, X, ChevronRight,
  Store, Bike, User, MapPin, Eye, ExternalLink, AlertTriangle,
  Trash2, RotateCcw, Info, Download, Upload
} from 'lucide-react';
import api from '../../api';
import toast from 'react-hot-toast';

const ROLE_TABS = [
  { id: 'ALL', label: 'All Users' },
  { id: 'CUSTOMER', label: 'Customers' },
  { id: 'RESTAURANT_OWNER', label: 'Restaurant Owners' },
  { id: 'RIDER', label: 'Riders' },
  { id: 'SUPER_ADMIN', label: 'Super Admins' },
  { id: 'TRASH', label: 'Trash (Deleted)' },
];

export default function Users() {
  const [selectedRole, setSelectedRole] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [totalCount, setTotalCount] = useState(0);

  // Drawer & Modal States
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editModalUser, setEditModalUser] = useState(null);
  const [resetModalUser, setResetModalUser] = useState(null);
  const [deactModalUser, setDeactModalUser] = useState(null);
  const [deleteModalUser, setDeleteModalUser] = useState(null);
  const [deleteReason, setDeleteReason] = useState('Account closure by admin');
  const [deleting, setDeleting] = useState(false);
  const [hardDeleteModalUser, setHardDeleteModalUser] = useState(null);
  const [hardDeleteReason, setHardDeleteReason] = useState('Permanent purge requested');
  const [hardDeleting, setHardDeleting] = useState(false);
  const [viewModalUser, setViewModalUser] = useState(null);
  const [loadingDetails, setLoadingDetails] = useState(false);

  // Create Form State
  const [createRole, setCreateRole] = useState('CUSTOMER');
  const [createForm, setCreateForm] = useState({
    username: '',
    password: '',
    full_name: '',
    phone: '',
    email: '',
    reason: '',
    // Restaurant Owner
    restaurant_name: '',
    cuisines: 'South Indian, Biryani',
    address: 'Anna Nagar, Chennai',
    lat: 13.0850,
    lng: 80.2101,
    opening_hours: '09:00 - 23:00',
    min_order: 100,
    delivery_radius_km: 8,
    logo_url: 'https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?auto=format&fit=crop&w=600',
    banner_url: 'https://images.unsplash.com/photo-1555396273-367ea4eb4db5?auto=format&fit=crop&w=1200',
    // Rider
    vehicle_type: 'Motorcycle',
    vehicle_number: 'TN-01-AB-1234',
    // Customer
    default_address: '14, College Road, Nungambakkam, Chennai',
  });
  const [creating, setCreating] = useState(false);

  // Reset Password State
  const [newPassword, setNewPassword] = useState('');
  const [resetReason, setResetReason] = useState('Admin manual password reset');
  const [resetting, setResetting] = useState(false);

  // Deactivate State
  const [deactReason, setDeactReason] = useState('');
  const [deactivating, setDeactivating] = useState(false);

  // Edit Form State
  const [editForm, setEditForm] = useState({});
  const [savingEdit, setSavingEdit] = useState(false);

  // Duplicate Conflict & Release States
  const [createConflict, setCreateConflict] = useState(null);
  const [editConflict, setEditConflict] = useState(null);
  const [releaseModalUser, setReleaseModalUser] = useState(null);
  const [releaseReason, setReleaseReason] = useState('Admin manual release of identifiers');
  const [releasing, setReleasing] = useState(false);

  const handleReleaseIdentifiers = async (uId, reason) => {
    setReleasing(true);
    try {
      const res = await api.post(`superadmin/users/${uId}/release-identifiers/`, { reason });
      toast.success(res.data.detail || 'Identifiers released successfully.');
      setReleaseModalUser(null);
      setCreateConflict(null);
      setEditConflict(null);
      fetchUsers();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to release identifiers');
    } finally {
      setReleasing(false);
    }
  };

  const fetchUsers = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (selectedRole === 'TRASH') {
        params.set('status', 'deleted');
      } else {
        if (selectedRole !== 'ALL') params.set('role', selectedRole);
        if (statusFilter !== 'all') params.set('status', statusFilter);
      }
      if (searchQuery.trim()) params.set('search', searchQuery.trim());

      const res = await api.get(`superadmin/users/?${params.toString()}`);
      if (res.data.results) {
        setUsers(res.data.results);
        setTotalCount(res.data.count || res.data.results.length);
      } else if (Array.isArray(res.data)) {
        setUsers(res.data);
        setTotalCount(res.data.length);
      }
    } catch (err) {
      toast.error('Failed to load users list');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsers();
  }, [selectedRole, statusFilter]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    fetchUsers();
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    if (!createForm.username || !createForm.password) {
      toast.error('Username and password are required');
      return;
    }
    if (createForm.password.length < 8) {
      toast.error('Password must be at least 8 characters long');
      return;
    }

    setCreating(true);
    try {
      const payload = {
        role: createRole,
        username: createForm.username.trim(),
        password: createForm.password,
        full_name: createForm.full_name.trim() || createForm.username.trim(),
        phone: createForm.phone.trim(),
        email: createForm.email.trim() || `${createForm.username.trim()}@foodzo.local`,
        reason: createForm.reason.trim() || `Created ${createRole} user via admin panel`,
      };

      if (createRole === 'RESTAURANT_OWNER') {
        payload.restaurant_name = createForm.restaurant_name.trim() || `${payload.full_name}'s Kitchen`;
        payload.cuisines = createForm.cuisines;
        payload.address = createForm.address;
        payload.lat = createForm.lat;
        payload.lng = createForm.lng;
        payload.opening_hours = createForm.opening_hours;
        payload.min_order = createForm.min_order;
        payload.delivery_radius_km = createForm.delivery_radius_km;
        payload.logo_url = createForm.logo_url;
        payload.banner_url = createForm.banner_url;
      } else if (createRole === 'RIDER') {
        payload.vehicle_type = createForm.vehicle_type;
        payload.vehicle_number = createForm.vehicle_number;
        payload.lat = createForm.lat;
        payload.lng = createForm.lng;
      } else if (createRole === 'CUSTOMER') {
        payload.default_address = createForm.default_address;
        payload.lat = createForm.lat;
        payload.lng = createForm.lng;
      }

      await api.post('superadmin/users/', payload);
      toast.success(`User ${createForm.username} created successfully!`);
      setDrawerOpen(false);
      setCreateConflict(null);
      setCreateForm({
        username: '', password: '', full_name: '', phone: '', email: '', reason: '',
        restaurant_name: '', cuisines: 'South Indian, Biryani', address: 'Anna Nagar, Chennai',
        lat: 13.0850, lng: 80.2101, opening_hours: '09:00 - 23:00', min_order: 100, delivery_radius_km: 8,
        logo_url: 'https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?auto=format&fit=crop&w=600',
        banner_url: 'https://images.unsplash.com/photo-1555396273-367ea4eb4db5?auto=format&fit=crop&w=1200',
        vehicle_type: 'Motorcycle', vehicle_number: 'TN-01-AB-1234',
        default_address: '14, College Road, Nungambakkam, Chennai',
      });
      fetchUsers();
    } catch (err) {
      const d = err.response?.data;
      if (d?.code === 'duplicate' || d?.errors) {
        const errSource = d.errors || d;
        const msg = Object.values(errSource)[0]?.[0] || Object.values(errSource)[0] || 'Duplicate identifier collision';
        toast.error(msg);
        const detailKey = Object.keys(d.details || {})[0];
        const detailObj = detailKey ? d.details[detailKey] : null;
        setCreateConflict({
          message: msg,
          field: detailKey,
          details: detailObj,
          can_restore: detailObj?.can_restore,
          user_id: detailObj?.user_id,
        });
      } else {
        const msg = err.response?.data?.username?.[0] || err.response?.data?.password?.[0] || err.response?.data?.detail || 'Failed to create user';
        toast.error(msg);
      }
    } finally {
      setCreating(false);
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    if (!newPassword || newPassword.length < 8) {
      toast.error('Password must be at least 8 characters long');
      return;
    }
    setResetting(true);
    try {
      await api.post(`superadmin/users/${resetModalUser.id}/reset-password/`, {
        new_password: newPassword,
        reason: resetReason,
      });
      toast.success(`Password for ${resetModalUser.username} reset successfully!`);
      setResetModalUser(null);
      setNewPassword('');
    } catch (err) {
      const msg = err.response?.data?.password?.[0] || err.response?.data?.detail || 'Failed to reset password';
      toast.error(msg);
    } finally {
      setResetting(false);
    }
  };

  const handleDeactivate = async (e) => {
    e.preventDefault();
    if (!deactReason.trim()) {
      toast.error('A non-empty reason is required');
      return;
    }
    setDeactivating(true);
    try {
      await api.post(`superadmin/users/${deactModalUser.id}/deactivate/`, {
        reason: deactReason.trim(),
      });
      toast.success(`User ${deactModalUser.username} deactivated.`);
      setDeactModalUser(null);
      setDeactReason('');
      fetchUsers();
    } catch (err) {
      const msg = err.response?.data?.detail || 'Failed to deactivate user';
      toast.error(msg);
    } finally {
      setDeactivating(false);
    }
  };

  const handleReactivate = async (user) => {
    try {
      await api.post(`superadmin/users/${user.id}/reactivate/`, {
        reason: 'Reactivated by super admin',
      });
      toast.success(`User ${user.username} reactivated!`);
      fetchUsers();
    } catch (err) {
      toast.error('Failed to reactivate user');
    }
  };

  const openEditModal = async (u) => {
    try {
      const res = await api.get(`superadmin/users/${u.id}/`);
      setEditModalUser(res.data);
      setEditForm({
        full_name: res.data.full_name || '',
        phone: res.data.phone || '',
        email: res.data.email || '',
        restaurant_name: res.data.restaurant?.name || '',
        cuisines: res.data.restaurant?.cuisines || '',
        address: res.data.restaurant?.address || '',
        vehicle_type: res.data.rider?.vehicle_type || '',
        vehicle_number: res.data.rider?.vehicle_number || '',
      });
    } catch {
      toast.error('Failed to load user details');
    }
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    setSavingEdit(true);
    try {
      await api.patch(`superadmin/users/${editModalUser.id}/`, editForm);
      toast.success('User updated successfully!');
      setEditModalUser(null);
      fetchUsers();
    } catch (err) {
      const msg = err.response?.data?.detail || 'Failed to save updates';
      toast.error(msg);
    } finally {
      setSavingEdit(false);
    }
  };

  const handleDelete = async (e) => {
    e.preventDefault();
    if (!deleteReason.trim()) {
      toast.error('A non-empty reason is required for deletion');
      return;
    }
    setDeleting(true);
    try {
      await api.delete(`superadmin/users/${deleteModalUser.id}/?reason=${encodeURIComponent(deleteReason.trim())}`);
      toast.success(`User ${deleteModalUser.username} moved to Trash.`);
      setDeleteModalUser(null);
      setDeleteReason('Account closure by admin');
      fetchUsers();
    } catch (err) {
      const msg = err.response?.data?.detail || 'Failed to delete user';
      toast.error(msg);
    } finally {
      setDeleting(false);
    }
  };

  const handleRestore = async (u) => {
    try {
      await api.post(`superadmin/users/${u.id}/restore/`, {
        reason: 'Restored from trash by super admin',
      });
      toast.success(`User ${u.username} restored successfully!`);
      fetchUsers();
    } catch (err) {
      const msg = err.response?.data?.detail || 'Failed to restore user';
      toast.error(msg);
    }
  };

  const handleHardDelete = async (e) => {
    e.preventDefault();
    setHardDeleting(true);
    try {
      await api.delete(`superadmin/users/${hardDeleteModalUser.id}/hard-delete/?reason=${encodeURIComponent(hardDeleteReason.trim())}`);
      toast.success(`User ${hardDeleteModalUser.username} permanently deleted.`);
      setHardDeleteModalUser(null);
      fetchUsers();
    } catch (err) {
      const msg = err.response?.data?.detail || 'Failed to permanently delete user';
      toast.error(msg);
    } finally {
      setHardDeleting(false);
    }
  };

  const openViewModal = async (u) => {
    setViewModalUser(u);
    setLoadingDetails(true);
    try {
      const res = await api.get(`superadmin/users/${u.id}/`);
      setViewModalUser(res.data);
    } catch {
      // Keep initial user object if detail call fails
    } finally {
      setLoadingDetails(false);
    }
  };

  const handleExportCsv = async () => {
    try {
      const res = await api.get('superadmin/users/export/', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', 'users_export.csv');
      document.body.appendChild(link);
      link.click();
      link.remove();
      toast.success('Users exported successfully.');
    } catch {
      toast.error('Failed to export users CSV.');
    }
  };

  const handleImportCsv = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const formData = new FormData();
    formData.append('file', file);
    try {
      await api.post('superadmin/users/import-csv/', formData);
      toast.success('Users imported successfully.');
      fetchUsers();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to import users CSV.');
    }
  };

  return (
    <div style={{ padding: '1.75rem', maxWidth: 1400, margin: '0 auto' }}>
      {/* Top Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.5rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h1 style={{ fontSize: '1.6rem', fontWeight: 800, margin: 0, display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <UsersIcon size={26} color="#E11D48" /> User Management
          </h1>
          <p style={{ margin: '0.25rem 0 0', color: 'var(--muted)', fontSize: '0.88rem' }}>
            Create and manage approved Customer, Restaurant Owner, Rider, and Super Admin accounts.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <button
            onClick={handleExportCsv}
            data-testid="sa-users-export"
            aria-label="Export Users CSV"
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem',
              padding: '0.65rem 1rem', backgroundColor: 'var(--surface)', color: 'var(--ink)',
              border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', fontWeight: 600,
              cursor: 'pointer', fontSize: '0.85rem'
            }}
          >
            <Download size={16} /> Export CSV
          </button>
          <label
            data-testid="sa-users-import"
            aria-label="Import Users CSV"
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem',
              padding: '0.65rem 1rem', backgroundColor: 'var(--surface)', color: 'var(--ink)',
              border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', fontWeight: 600,
              cursor: 'pointer', fontSize: '0.85rem'
            }}
          >
            <Upload size={16} /> Import CSV
            <input type="file" accept=".csv" onChange={handleImportCsv} style={{ display: 'none' }} />
          </label>
          <button
            onClick={() => setDrawerOpen(true)}
            data-testid="sa-users-create"
            aria-label="Open Create User Modal"
            style={{
              display: 'flex', alignItems: 'center', gap: '0.5rem',
              padding: '0.65rem 1.2rem', backgroundColor: '#E11D48', color: '#fff',
              border: 'none', borderRadius: 'var(--radius-md)', fontWeight: 700,
              cursor: 'pointer', boxShadow: '0 4px 12px rgba(225, 29, 72, 0.25)'
            }}
          >
            <UserPlus size={18} /> Create User
          </button>
        </div>
      </div>

      {/* Role Tabs */}
      <div style={{ display: 'flex', gap: '0.5rem', borderBottom: '1px solid var(--border)', marginBottom: '1.25rem', overflowX: 'auto', paddingBottom: '0.25rem' }}>
        {ROLE_TABS.map((tab) => {
          const active = selectedRole === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setSelectedRole(tab.id)}
              data-testid="sa-users-role-filter"
              aria-label={`Filter by ${tab.label}`}
              style={{
                padding: '0.6rem 1rem',
                border: 'none',
                background: 'transparent',
                fontWeight: active ? 700 : 500,
                color: active ? '#E11D48' : 'var(--muted)',
                borderBottom: active ? '2.5px solid #E11D48' : '2.5px solid transparent',
                cursor: 'pointer',
                whiteSpace: 'nowrap',
                fontSize: '0.9rem',
              }}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Filters and Search Bar */}
      <div style={{ display: 'flex', gap: '1rem', marginBottom: '1.25rem', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between' }}>
        <form onSubmit={handleSearchSubmit} style={{ display: 'flex', gap: '0.5rem', flex: 1, minWidth: 260, maxWidth: 450 }}>
          <div style={{ position: 'relative', width: '100%' }}>
            <Search size={16} color="var(--muted)" style={{ position: 'absolute', left: 12, top: 11 }} />
            <input
              type="text"
              data-testid="sa-users-search"
              aria-label="Search users"
              placeholder="Search by username, name, phone, or email..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{
                width: '100%',
                padding: '0.55rem 0.75rem 0.55rem 2.25rem',
                backgroundColor: 'var(--surface)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-md)',
                color: 'var(--ink)',
                fontSize: '0.88rem',
              }}
            />
          </div>
          <button
            type="submit"
            style={{
              padding: '0.55rem 1rem',
              backgroundColor: 'var(--surface)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-md)',
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            Filter
          </button>
        </form>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <label style={{ fontSize: '0.82rem', color: 'var(--muted)', fontWeight: 600 }}>Status:</label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            style={{
              padding: '0.5rem 0.85rem',
              backgroundColor: 'var(--surface)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-md)',
              color: 'var(--ink)',
              fontSize: '0.85rem',
              fontWeight: 600,
            }}
          >
            <option value="all">All Status</option>
            <option value="active">Active Only</option>
            <option value="deactivated">Deactivated Only</option>
            <option value="deleted">Trash / Deleted Only</option>
          </select>
          <span style={{ fontSize: '0.82rem', color: 'var(--muted)', fontWeight: 600 }}>
            {totalCount} total
          </span>
        </div>
      </div>

      {/* Users Table */}
      <div style={{ backgroundColor: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius-lg)', overflow: 'hidden' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.88rem' }}>
          <thead>
            <tr style={{ borderBottom: '1px solid var(--border)', backgroundColor: 'rgba(0,0,0,0.02)' }}>
              <th style={{ padding: '0.85rem 1rem', fontWeight: 700, color: 'var(--muted)', fontSize: '0.78rem', textTransform: 'uppercase' }}>User</th>
              <th style={{ padding: '0.85rem 1rem', fontWeight: 700, color: 'var(--muted)', fontSize: '0.78rem', textTransform: 'uppercase' }}>Role</th>
              <th style={{ padding: '0.85rem 1rem', fontWeight: 700, color: 'var(--muted)', fontSize: '0.78rem', textTransform: 'uppercase' }}>Details / Association</th>
              <th style={{ padding: '0.85rem 1rem', fontWeight: 700, color: 'var(--muted)', fontSize: '0.78rem', textTransform: 'uppercase' }}>Contact</th>
              <th style={{ padding: '0.85rem 1rem', fontWeight: 700, color: 'var(--muted)', fontSize: '0.78rem', textTransform: 'uppercase' }}>Status</th>
              <th style={{ padding: '0.85rem 1rem', fontWeight: 700, color: 'var(--muted)', fontSize: '0.78rem', textTransform: 'uppercase', textAlign: 'right' }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={6} style={{ padding: '3rem', textAlign: 'center', color: 'var(--muted)' }}>
                  Loading users directory...
                </td>
              </tr>
            ) : users.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: '3rem', textAlign: 'center', color: 'var(--muted)' }}>
                  No users found matching current filters.
                </td>
              </tr>
            ) : (
              users.map((u) => {
                const isSuperAdmin = u.role === 'SUPER_ADMIN';
                const isOwner = u.role === 'RESTAURANT_OWNER';
                const isRider = u.role === 'RIDER' || u.role === 'DELIVERY';

                return (
                  <tr key={u.id} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '0.85rem 1rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                        <div
                          style={{
                            width: 34, height: 34, borderRadius: '50%',
                            backgroundColor: isSuperAdmin ? '#E11D48' : isOwner ? 'var(--primary)' : isRider ? '#0EA5E9' : '#10B981',
                            color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center',
                            fontWeight: 700, fontSize: '0.82rem'
                          }}
                        >
                          {isSuperAdmin ? <Shield size={16} /> : isOwner ? <Store size={16} /> : isRider ? <Bike size={16} /> : <User size={16} />}
                        </div>
                        <div>
                          <div style={{ fontWeight: 700, color: 'var(--ink)' }}>{u.username}</div>
                          <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>{u.full_name || 'No name set'}</div>
                        </div>
                      </div>
                    </td>

                    <td style={{ padding: '0.85rem 1rem' }}>
                      <span
                        style={{
                          fontSize: '0.72rem', fontWeight: 800, padding: '0.2rem 0.55rem',
                          borderRadius: 4, letterSpacing: '0.04em', textTransform: 'uppercase',
                          backgroundColor: isSuperAdmin ? 'rgba(225, 29, 72, 0.1)' : isOwner ? 'rgba(255, 107, 53, 0.1)' : isRider ? 'rgba(14, 165, 233, 0.1)' : 'rgba(16, 185, 129, 0.1)',
                          color: isSuperAdmin ? '#E11D48' : isOwner ? 'var(--primary)' : isRider ? '#0EA5E9' : '#10B981',
                        }}
                      >
                        {u.role}
                      </span>
                    </td>

                    <td style={{ padding: '0.85rem 1rem' }}>
                      {isOwner && u.restaurant && (
                        <div>
                          <div style={{ fontWeight: 600 }}>{u.restaurant.name}</div>
                          <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>{u.restaurant.cuisine}</div>
                        </div>
                      )}
                      {isRider && u.rider && (
                        <div>
                          <div style={{ fontWeight: 600 }}>{u.rider.vehicle_type} ({u.rider.vehicle_number || 'No plate'})</div>
                          <div style={{ fontSize: '0.75rem', color: u.rider.is_online ? '#10B981' : 'var(--muted)' }}>
                            {u.rider.is_online ? '● Online' : 'Offline'}
                          </div>
                        </div>
                      )}
                      {u.role === 'CUSTOMER' && u.customer && (
                        <div style={{ fontSize: '0.78rem', color: 'var(--muted)', maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {u.customer.default_address || 'No saved address'}
                        </div>
                      )}
                      {isSuperAdmin && (
                        <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Full System Privileges</span>
                      )}
                    </td>

                    <td style={{ padding: '0.85rem 1rem' }}>
                      <div style={{ fontSize: '0.82rem', fontWeight: 500 }}>{u.phone || '—'}</div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>{u.email}</div>
                    </td>

                    <td style={{ padding: '0.85rem 1rem' }}>
                      {u.is_deleted || selectedRole === 'TRASH' ? (
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'var(--muted)', fontWeight: 700, fontSize: '0.75rem', backgroundColor: 'rgba(100,116,139,0.12)', padding: '2px 8px', borderRadius: 4 }}>
                          <Trash2 size={12} /> Deleted (In Trash)
                        </span>
                      ) : u.is_active ? (
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: '#10B981', fontWeight: 700, fontSize: '0.75rem' }}>
                          <CheckCircle2 size={13} /> Active
                        </span>
                      ) : (
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: '#E11D48', fontWeight: 700, fontSize: '0.75rem' }}>
                          <AlertCircle size={13} /> Deactivated
                        </span>
                      )}
                    </td>

                    <td style={{ padding: '0.85rem 1rem', textAlign: 'right' }}>
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: '0.4rem', flexWrap: 'wrap' }}>
                        {/* READ: View Details */}
                        <button
                          onClick={() => openViewModal(u)}
                          title="View detailed profile"
                          style={{
                            padding: '0.35rem 0.6rem', backgroundColor: 'transparent',
                            border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)',
                            fontSize: '0.76rem', fontWeight: 600, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 3
                          }}
                        >
                          <Eye size={12} /> View
                        </button>

                        {/* If in Trash: Show Restore & Permanent Purge */}
                        {u.is_deleted || selectedRole === 'TRASH' ? (
                          <>
                            <button
                              onClick={() => handleRestore(u)}
                              title="Restore account from Trash"
                              data-testid="sa-users-restore"
                              aria-label="Restore Soft-Deleted User"
                              style={{
                                padding: '0.35rem 0.65rem', backgroundColor: 'rgba(16, 185, 129, 0.08)',
                                color: '#10B981', border: '1px solid rgba(16, 185, 129, 0.25)', borderRadius: 'var(--radius-sm)',
                                fontSize: '0.76rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 3
                              }}
                            >
                              <RotateCcw size={12} /> Restore
                            </button>
                            <button
                              onClick={() => setHardDeleteModalUser(u)}
                              title="Permanently erase record"
                              data-testid="sa-users-permanent-delete"
                              aria-label="Delete Permanently and Release Identifiers"
                              style={{
                                padding: '0.35rem 0.65rem', backgroundColor: 'rgba(225, 29, 72, 0.08)',
                                color: '#E11D48', border: '1px solid rgba(225, 29, 72, 0.25)', borderRadius: 'var(--radius-sm)',
                                fontSize: '0.76rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 3
                              }}
                            >
                              <Trash2 size={12} /> Purge
                            </button>
                          </>
                        ) : (
                          <>
                            {/* UPDATE: Edit profile */}
                            <button
                              onClick={() => openEditModal(u)}
                              data-testid="sa-users-edit"
                              aria-label="Edit User Profile"
                              style={{
                                padding: '0.35rem 0.65rem', backgroundColor: 'transparent',
                                border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)',
                                fontSize: '0.76rem', fontWeight: 600, cursor: 'pointer'
                              }}
                            >
                              Edit
                            </button>

                            {/* UPDATE: Reset Password */}
                            <button
                              onClick={() => setResetModalUser(u)}
                              style={{
                                padding: '0.35rem 0.65rem', backgroundColor: 'transparent',
                                border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)',
                                fontSize: '0.76rem', fontWeight: 600, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 3
                              }}
                            >
                              <Key size={12} /> Reset PW
                            </button>

                            {/* UPDATE: Deactivate or Reactivate */}
                            {u.is_active ? (
                              <button
                                onClick={() => setDeactModalUser(u)}
                                data-testid="sa-users-toggle-active"
                                aria-label="Suspend or Deactivate User"
                                style={{
                                  padding: '0.35rem 0.65rem', backgroundColor: 'rgba(225, 29, 72, 0.08)',
                                  color: '#E11D48', border: '1px solid rgba(225, 29, 72, 0.25)', borderRadius: 'var(--radius-sm)',
                                  fontSize: '0.76rem', fontWeight: 700, cursor: 'pointer'
                                }}
                              >
                                Deactivate
                              </button>
                            ) : (
                              <button
                                onClick={() => handleReactivate(u)}
                                data-testid="sa-users-toggle-active"
                                aria-label="Reactivate User"
                                style={{
                                  padding: '0.35rem 0.65rem', backgroundColor: 'rgba(16, 185, 129, 0.08)',
                                  color: '#10B981', border: '1px solid rgba(16, 185, 129, 0.25)', borderRadius: 'var(--radius-sm)',
                                  fontSize: '0.76rem', fontWeight: 700, cursor: 'pointer'
                                }}
                              >
                                Reactivate
                              </button>
                            )}

                            {/* DELETE: Soft Delete to Trash */}
                            <button
                              onClick={() => setDeleteModalUser(u)}
                              title="Delete user account"
                              data-testid="sa-users-delete"
                              aria-label="Soft Delete User Account"
                              style={{
                                padding: '0.35rem 0.65rem', backgroundColor: 'rgba(225, 29, 72, 0.05)',
                                color: '#E11D48', border: '1px solid rgba(225, 29, 72, 0.2)', borderRadius: 'var(--radius-sm)',
                                fontSize: '0.76rem', fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 3
                              }}
                            >
                              <Trash2 size={12} /> Delete
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* CREATE USER DRAWER */}
      {drawerOpen && (
        <div style={{ position: 'fixed', inset: 0, zIndex: 999, display: 'flex', justifyContent: 'flex-end', backgroundColor: 'rgba(0,0,0,0.5)' }}>
          <div
            style={{
              width: 520, maxWidth: '100%', height: '100vh', backgroundColor: 'var(--surface)',
              boxShadow: '-4px 0 24px rgba(0,0,0,0.15)', display: 'flex', flexDirection: 'column',
              overflowY: 'auto'
            }}
          >
            {/* Drawer Header */}
            <div style={{ padding: '1.25rem 1.5rem', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                <UserPlus size={20} color="#E11D48" />
                <h3 style={{ margin: 0, fontSize: '1.15rem', fontWeight: 800 }}>Create New User</h3>
              </div>
              <button
                onClick={() => setDrawerOpen(false)}
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)' }}
              >
                <X size={20} />
              </button>
            </div>

            {/* Role Select Bar */}
            <div style={{ padding: '1rem 1.5rem', borderBottom: '1px solid var(--border)', backgroundColor: 'rgba(0,0,0,0.015)' }}>
              <label style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>Select User Role</label>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.5rem', marginTop: '0.5rem' }}>
                {[
                  { id: 'CUSTOMER', label: 'Customer', icon: User },
                  { id: 'RESTAURANT_OWNER', label: 'Restaurant Owner', icon: Store },
                  { id: 'RIDER', label: 'Rider', icon: Bike },
                  { id: 'SUPER_ADMIN', label: 'Super Admin', icon: Shield },
                ].map((r) => {
                  const Icon = r.icon;
                  const isSel = createRole === r.id;
                  return (
                    <button
                      key={r.id}
                      type="button"
                      onClick={() => setCreateRole(r.id)}
                      style={{
                        padding: '0.65rem 0.85rem',
                        backgroundColor: isSel ? '#E11D48' : 'var(--bg)',
                        color: isSel ? '#fff' : 'var(--ink)',
                        border: `1px solid ${isSel ? '#E11D48' : 'var(--border)'}`,
                        borderRadius: 'var(--radius-md)',
                        fontWeight: 700,
                        fontSize: '0.82rem',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.5rem',
                        cursor: 'pointer',
                        transition: 'all 0.15s ease'
                      }}
                    >
                      <Icon size={16} /> {r.label}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Form */}
            <form onSubmit={handleCreateUser} style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.1rem', flex: 1 }}>
              {/* Conflict Alert Banner */}
              {createConflict && (
                <div style={{
                  background: '#FFF1F2',
                  border: '1px solid #FECDD3',
                  borderRadius: 'var(--radius-md)',
                  padding: '12px 14px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '8px'
                }}>
                  <div style={{ fontSize: '0.82rem', color: '#9F1239', fontWeight: 600 }}>
                    ⚠️ {createConflict.message}
                  </div>
                  {createConflict.can_restore && (
                    <div style={{ display: 'flex', gap: '8px', marginTop: '4px' }}>
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            await api.post(`superadmin/users/${createConflict.user_id}/restore/`, { reason: 'Restored from Create Drawer' });
                            toast.success('User restored successfully!');
                            setCreateConflict(null);
                            setDrawerOpen(false);
                            fetchUsers();
                          } catch (rErr) {
                            toast.error(rErr.response?.data?.detail || 'Failed to restore user');
                          }
                        }}
                        style={{
                          padding: '6px 12px',
                          fontSize: '0.78rem',
                          fontWeight: 700,
                          borderRadius: 6,
                          background: '#059669',
                          color: '#fff',
                          border: 'none',
                          cursor: 'pointer'
                        }}
                      >
                        Restore User
                      </button>
                      <button
                        type="button"
                        onClick={() => setReleaseModalUser({ id: createConflict.user_id, name: createConflict.details?.name || 'Deleted account' })}
                        style={{
                          padding: '6px 12px',
                          fontSize: '0.78rem',
                          fontWeight: 700,
                          borderRadius: 6,
                          background: '#DC2626',
                          color: '#fff',
                          border: 'none',
                          cursor: 'pointer'
                        }}
                      >
                        Release Identifiers
                      </button>
                    </div>
                  )}
                </div>
              )}

              {/* Account Credentials */}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem' }}>
                <div>
                  <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Username *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. owner_spice"
                    value={createForm.username}
                    onChange={(e) => setCreateForm({ ...createForm, username: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                  />
                </div>
                <div>
                  <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Password (min 8 chars, letter+digit) *</label>
                  <input
                    type="password"
                    required
                    placeholder="e.g. StrongPass123"
                    value={createForm.password}
                    onChange={(e) => setCreateForm({ ...createForm, password: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                  />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem' }}>
                <div>
                  <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Full Name *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g. Suresh Raina"
                    value={createForm.full_name}
                    onChange={(e) => setCreateForm({ ...createForm, full_name: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                  />
                </div>
                <div>
                  <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Phone</label>
                  <input
                    type="text"
                    placeholder="9876543210"
                    value={createForm.phone}
                    onChange={(e) => setCreateForm({ ...createForm, phone: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                  />
                </div>
              </div>

              <div>
                <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Email Address</label>
                <input
                  type="email"
                  placeholder="user@foodzo.com"
                  value={createForm.email}
                  onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })}
                  style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                />
              </div>

              {/* ROLE SPECIFIC FIELDS */}
              {createRole === 'RESTAURANT_OWNER' && (
                <div style={{ padding: '1rem', backgroundColor: 'rgba(255, 107, 53, 0.05)', borderRadius: 'var(--radius-md)', border: '1px solid rgba(255, 107, 53, 0.2)', display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                  <div style={{ fontWeight: 800, fontSize: '0.88rem', color: 'var(--primary)', display: 'flex', alignItems: 'center', gap: 6 }}>
                    <Store size={16} /> Restaurant Information
                  </div>

                  <div>
                    <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Restaurant Name *</label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. Spice Garden"
                      value={createForm.restaurant_name}
                      onChange={(e) => setCreateForm({ ...createForm, restaurant_name: e.target.value })}
                      style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                    />
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Cuisines</label>
                      <input
                        type="text"
                        placeholder="South Indian, Biryani"
                        value={createForm.cuisines}
                        onChange={(e) => setCreateForm({ ...createForm, cuisines: e.target.value })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      />
                    </div>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Opening Hours</label>
                      <input
                        type="text"
                        placeholder="09:00 - 23:00"
                        value={createForm.opening_hours}
                        onChange={(e) => setCreateForm({ ...createForm, opening_hours: e.target.value })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      />
                    </div>
                  </div>

                  <div>
                    <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Address</label>
                    <input
                      type="text"
                      placeholder="12 Anna Nagar, Chennai"
                      value={createForm.address}
                      onChange={(e) => setCreateForm({ ...createForm, address: e.target.value })}
                      style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                    />
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Latitude</label>
                      <input
                        type="number"
                        step="0.0001"
                        value={createForm.lat}
                        onChange={(e) => setCreateForm({ ...createForm, lat: parseFloat(e.target.value) })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      />
                    </div>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Longitude</label>
                      <input
                        type="number"
                        step="0.0001"
                        value={createForm.lng}
                        onChange={(e) => setCreateForm({ ...createForm, lng: parseFloat(e.target.value) })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      />
                    </div>
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Delivery Radius (km)</label>
                      <input
                        type="number"
                        value={createForm.delivery_radius_km}
                        onChange={(e) => setCreateForm({ ...createForm, delivery_radius_km: parseFloat(e.target.value) })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      />
                    </div>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Min Order Amount (₹)</label>
                      <input
                        type="number"
                        value={createForm.min_order}
                        onChange={(e) => setCreateForm({ ...createForm, min_order: parseFloat(e.target.value) })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      />
                    </div>
                  </div>

                  <div>
                    <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Logo Image URL (Pasted direct https)</label>
                    <input
                      type="url"
                      placeholder="https://images.unsplash.com/photo-..."
                      value={createForm.logo_url}
                      onChange={(e) => setCreateForm({ ...createForm, logo_url: e.target.value })}
                      style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                    />
                    {createForm.logo_url && (
                      <div style={{ marginTop: '0.4rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <img src={createForm.logo_url} alt="Logo Preview" style={{ width: 40, height: 40, objectFit: 'cover', borderRadius: 6, border: '1px solid var(--border)' }} onError={(e) => { e.target.style.display = 'none'; }} />
                        <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Logo Live Preview</span>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {createRole === 'RIDER' && (
                <div style={{ padding: '1rem', backgroundColor: 'rgba(14, 165, 233, 0.05)', borderRadius: 'var(--radius-md)', border: '1px solid rgba(14, 165, 233, 0.2)', display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                  <div style={{ fontWeight: 800, fontSize: '0.88rem', color: '#0EA5E9', display: 'flex', alignItems: 'center', gap: 6 }}>
                    <Bike size={16} /> Rider Profile & Vehicle
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Vehicle Type</label>
                      <select
                        value={createForm.vehicle_type}
                        onChange={(e) => setCreateForm({ ...createForm, vehicle_type: e.target.value })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      >
                        <option value="Motorcycle">Motorcycle</option>
                        <option value="Scooter">Scooter</option>
                        <option value="Electric Scooter">Electric Scooter</option>
                        <option value="Bicycle">Bicycle</option>
                      </select>
                    </div>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Vehicle Plate Number</label>
                      <input
                        type="text"
                        placeholder="TN-01-AB-1234"
                        value={createForm.vehicle_number}
                        onChange={(e) => setCreateForm({ ...createForm, vehicle_number: e.target.value })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      />
                    </div>
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Initial Latitude</label>
                      <input
                        type="number"
                        step="0.0001"
                        value={createForm.lat}
                        onChange={(e) => setCreateForm({ ...createForm, lat: parseFloat(e.target.value) })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      />
                    </div>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Initial Longitude</label>
                      <input
                        type="number"
                        step="0.0001"
                        value={createForm.lng}
                        onChange={(e) => setCreateForm({ ...createForm, lng: parseFloat(e.target.value) })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      />
                    </div>
                  </div>
                </div>
              )}

              {createRole === 'CUSTOMER' && (
                <div style={{ padding: '1rem', backgroundColor: 'rgba(16, 185, 129, 0.05)', borderRadius: 'var(--radius-md)', border: '1px solid rgba(16, 185, 129, 0.2)', display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
                  <div style={{ fontWeight: 800, fontSize: '0.88rem', color: '#10B981', display: 'flex', alignItems: 'center', gap: 6 }}>
                    <User size={16} /> Customer Saved Address
                  </div>
                  <div>
                    <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Default Delivery Address</label>
                    <input
                      type="text"
                      placeholder="14, College Road, Nungambakkam, Chennai"
                      value={createForm.default_address}
                      onChange={(e) => setCreateForm({ ...createForm, default_address: e.target.value })}
                      style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                    />
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Latitude</label>
                      <input
                        type="number"
                        step="0.0001"
                        value={createForm.lat}
                        onChange={(e) => setCreateForm({ ...createForm, lat: parseFloat(e.target.value) })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      />
                    </div>
                    <div>
                      <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Longitude</label>
                      <input
                        type="number"
                        step="0.0001"
                        value={createForm.lng}
                        onChange={(e) => setCreateForm({ ...createForm, lng: parseFloat(e.target.value) })}
                        style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                      />
                    </div>
                  </div>
                </div>
              )}

              {/* Audit Reason */}
              <div>
                <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Audit Reason</label>
                <input
                  type="text"
                  placeholder="Reason for onboarding (logged in AuditLog)"
                  value={createForm.reason}
                  onChange={(e) => setCreateForm({ ...createForm, reason: e.target.value })}
                  style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                />
              </div>

              {/* Action Buttons */}
              <div style={{ marginTop: 'auto', paddingTop: '1rem', borderTop: '1px solid var(--border)', display: 'flex', gap: '0.75rem' }}>
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  style={{ flex: 1, padding: '0.65rem', border: '1px solid var(--border)', backgroundColor: 'transparent', borderRadius: 6, fontWeight: 600, cursor: 'pointer' }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  style={{ flex: 2, padding: '0.65rem', border: 'none', backgroundColor: '#E11D48', color: '#fff', borderRadius: 6, fontWeight: 700, cursor: creating ? 'not-allowed' : 'pointer' }}
                >
                  {creating ? 'Creating Account...' : `Create ${createRole} Account`}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* RESET PASSWORD MODAL */}
      {resetModalUser && (
        <div style={{ position: 'fixed', inset: 0, zIndex: 1000, display: 'flex', alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.5)' }}>
          <div style={{ width: 440, backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-lg)', padding: '1.5rem', boxShadow: '0 20px 40px rgba(0,0,0,0.2)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
              <Key size={22} color="#E11D48" />
              <h3 style={{ margin: 0, fontSize: '1.2rem', fontWeight: 800 }}>Reset Password</h3>
            </div>
            <p style={{ margin: '0 0 1rem', fontSize: '0.85rem', color: 'var(--muted)' }}>
              Enter a new secure password for user <strong>{resetModalUser.username}</strong>. The previous password will stop working immediately.
            </p>
            <form onSubmit={handleResetPassword} style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              <div>
                <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>New Password (min 8 chars, letter+digit) *</label>
                <input
                  type="password"
                  required
                  placeholder="NewStrongPass123"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  style={{ width: '100%', padding: '0.55rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                />
              </div>
              <div>
                <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Reason for Password Reset</label>
                <input
                  type="text"
                  placeholder="e.g. User requested credential change"
                  value={resetReason}
                  onChange={(e) => setResetReason(e.target.value)}
                  style={{ width: '100%', padding: '0.55rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                />
              </div>
              <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.5rem' }}>
                <button
                  type="button"
                  onClick={() => setResetModalUser(null)}
                  style={{ flex: 1, padding: '0.6rem', border: '1px solid var(--border)', backgroundColor: 'transparent', borderRadius: 6, fontWeight: 600, cursor: 'pointer' }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={resetting}
                  style={{ flex: 1, padding: '0.6rem', border: 'none', backgroundColor: '#E11D48', color: '#fff', borderRadius: 6, fontWeight: 700, cursor: resetting ? 'not-allowed' : 'pointer' }}
                >
                  {resetting ? 'Resetting...' : 'Confirm Reset'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* DEACTIVATE CONFIRMATION MODAL */}
      {deactModalUser && (
        <div style={{ position: 'fixed', inset: 0, zIndex: 1000, display: 'flex', alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.5)' }}>
          <div style={{ width: 440, backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-lg)', padding: '1.5rem', boxShadow: '0 20px 40px rgba(0,0,0,0.2)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem', color: '#E11D48' }}>
              <AlertTriangle size={22} />
              <h3 style={{ margin: 0, fontSize: '1.2rem', fontWeight: 800 }}>Deactivate Account</h3>
            </div>
            <p style={{ margin: '0 0 1rem', fontSize: '0.85rem', color: 'var(--ink)' }}>
              Are you sure you want to deactivate <strong>{deactModalUser.username}</strong> ({deactModalUser.role})?
              {deactModalUser.role === 'SUPER_ADMIN' && (
                <span style={{ display: 'block', marginTop: '0.5rem', color: '#E11D48', fontWeight: 600 }}>
                  Note: The last remaining Super Admin cannot be deactivated.
                </span>
              )}
            </p>
            <form onSubmit={handleDeactivate} style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              <div>
                <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Mandatory Audit Reason *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Terms violation or partner request"
                  value={deactReason}
                  onChange={(e) => setDeactReason(e.target.value)}
                  style={{ width: '100%', padding: '0.55rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                />
              </div>
              <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.5rem' }}>
                <button
                  type="button"
                  onClick={() => setDeactModalUser(null)}
                  style={{ flex: 1, padding: '0.6rem', border: '1px solid var(--border)', backgroundColor: 'transparent', borderRadius: 6, fontWeight: 600, cursor: 'pointer' }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={deactivating}
                  style={{ flex: 1, padding: '0.6rem', border: 'none', backgroundColor: '#E11D48', color: '#fff', borderRadius: 6, fontWeight: 700, cursor: deactivating ? 'not-allowed' : 'pointer' }}
                >
                  {deactivating ? 'Deactivating...' : 'Confirm Deactivate'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* EDIT MODAL */}
      {editModalUser && (
        <div style={{ position: 'fixed', inset: 0, zIndex: 1000, display: 'flex', alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.5)' }}>
          <div style={{ width: 500, backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-lg)', padding: '1.5rem', boxShadow: '0 20px 40px rgba(0,0,0,0.2)' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
              <h3 style={{ margin: 0, fontSize: '1.2rem', fontWeight: 800 }}>Edit User #{editModalUser.id} ({editModalUser.username})</h3>
              <button onClick={() => setEditModalUser(null)} style={{ background: 'none', border: 'none', cursor: 'pointer' }}><X size={18} /></button>
            </div>
            <form onSubmit={handleSaveEdit} style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              <div>
                <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Full Name</label>
                <input
                  type="text"
                  value={editForm.full_name}
                  onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                  style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <div>
                  <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Phone</label>
                  <input
                    type="text"
                    value={editForm.phone}
                    onChange={(e) => setEditForm({ ...editForm, phone: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                  />
                </div>
                <div>
                  <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Email</label>
                  <input
                    type="email"
                    value={editForm.email}
                    onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                    style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                  />
                </div>
              </div>

              {editModalUser.role === 'RESTAURANT_OWNER' && (
                <>
                  <div>
                    <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Restaurant Name</label>
                    <input
                      type="text"
                      value={editForm.restaurant_name}
                      onChange={(e) => setEditForm({ ...editForm, restaurant_name: e.target.value })}
                      style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                    />
                  </div>
                  <div>
                    <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Cuisines</label>
                    <input
                      type="text"
                      value={editForm.cuisines}
                      onChange={(e) => setEditForm({ ...editForm, cuisines: e.target.value })}
                      style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                    />
                  </div>
                </>
              )}

              {editModalUser.role === 'RIDER' && (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                  <div>
                    <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Vehicle Type</label>
                    <input
                      type="text"
                      value={editForm.vehicle_type}
                      onChange={(e) => setEditForm({ ...editForm, vehicle_type: e.target.value })}
                      style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                    />
                  </div>
                  <div>
                    <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Vehicle Number</label>
                    <input
                      type="text"
                      value={editForm.vehicle_number}
                      onChange={(e) => setEditForm({ ...editForm, vehicle_number: e.target.value })}
                      style={{ width: '100%', padding: '0.5rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                    />
                  </div>
                </div>
              )}

              <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.5rem' }}>
                <button
                  type="button"
                  onClick={() => setEditModalUser(null)}
                  style={{ flex: 1, padding: '0.6rem', border: '1px solid var(--border)', backgroundColor: 'transparent', borderRadius: 6, fontWeight: 600, cursor: 'pointer' }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingEdit}
                  style={{ flex: 1, padding: '0.6rem', border: 'none', backgroundColor: '#E11D48', color: '#fff', borderRadius: 6, fontWeight: 700, cursor: savingEdit ? 'not-allowed' : 'pointer' }}
                >
                  {savingEdit ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* DELETE CONFIRMATION MODAL (SOFT DELETE) */}
      {deleteModalUser && (
        <div style={{ position: 'fixed', inset: 0, zIndex: 1000, display: 'flex', alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.5)' }}>
          <div style={{ width: 460, backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-lg)', padding: '1.5rem', boxShadow: '0 20px 40px rgba(0,0,0,0.2)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem', color: '#E11D48' }}>
              <Trash2 size={24} />
              <h3 style={{ margin: 0, fontSize: '1.2rem', fontWeight: 800 }}>Move User to Trash</h3>
            </div>
            <p style={{ margin: '0 0 1rem', fontSize: '0.85rem', color: 'var(--ink)' }}>
              Are you sure you want to soft-delete <strong>{deleteModalUser.username}</strong> ({deleteModalUser.role})?
              Account access will be immediately deactivated and moved to Trash, while historical order and audit logs will remain intact.
            </p>
            <form onSubmit={handleDelete} style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              <div>
                <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Mandatory Audit Reason *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Account closure request or policy violation"
                  value={deleteReason}
                  onChange={(e) => setDeleteReason(e.target.value)}
                  style={{ width: '100%', padding: '0.55rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                />
              </div>
              <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.5rem' }}>
                <button
                  type="button"
                  onClick={() => setDeleteModalUser(null)}
                  style={{ flex: 1, padding: '0.6rem', border: '1px solid var(--border)', backgroundColor: 'transparent', borderRadius: 6, fontWeight: 600, cursor: 'pointer' }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={deleting}
                  style={{ flex: 1, padding: '0.6rem', border: 'none', backgroundColor: '#E11D48', color: '#fff', borderRadius: 6, fontWeight: 700, cursor: deleting ? 'not-allowed' : 'pointer' }}
                >
                  {deleting ? 'Moving to Trash...' : 'Confirm Delete'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* PERMANENT HARD DELETE MODAL */}
      {hardDeleteModalUser && (
        <div style={{ position: 'fixed', inset: 0, zIndex: 1000, display: 'flex', alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.5)' }}>
          <div style={{ width: 460, backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-lg)', padding: '1.5rem', boxShadow: '0 20px 40px rgba(0,0,0,0.2)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem', color: '#E11D48' }}>
              <AlertTriangle size={24} />
              <h3 style={{ margin: 0, fontSize: '1.2rem', fontWeight: 800 }}>Permanently Erase User</h3>
            </div>
            <p style={{ margin: '0 0 1rem', fontSize: '0.85rem', color: 'var(--ink)' }}>
              Permanently purge <strong>{hardDeleteModalUser.username}</strong> from the database?
              <span style={{ display: 'block', marginTop: '0.5rem', color: '#E11D48', fontWeight: 600 }}>
                ⚠️ Warning: This action cannot be undone. Users with existing order or transaction records cannot be permanently purged to protect financial integrity.
              </span>
            </p>
            <form onSubmit={handleHardDelete} style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
              <div>
                <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '0.3rem' }}>Audit Reason for Permanent Purge *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. GDPR Right to be Forgotten compliance"
                  value={hardDeleteReason}
                  onChange={(e) => setHardDeleteReason(e.target.value)}
                  style={{ width: '100%', padding: '0.55rem 0.75rem', borderRadius: 6, border: '1px solid var(--border)', backgroundColor: 'var(--bg)', color: 'var(--ink)' }}
                />
              </div>
              <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.5rem' }}>
                <button
                  type="button"
                  onClick={() => setHardDeleteModalUser(null)}
                  style={{ flex: 1, padding: '0.6rem', border: '1px solid var(--border)', backgroundColor: 'transparent', borderRadius: 6, fontWeight: 600, cursor: 'pointer' }}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={hardDeleting}
                  style={{ flex: 1, padding: '0.6rem', border: 'none', backgroundColor: '#E11D48', color: '#fff', borderRadius: 6, fontWeight: 700, cursor: hardDeleting ? 'not-allowed' : 'pointer' }}
                >
                  {hardDeleting ? 'Purging...' : 'Permanently Purge'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* USER DETAILS MODAL (READ / VIEW) */}
      {viewModalUser && (
        <div style={{ position: 'fixed', inset: 0, zIndex: 1000, display: 'flex', alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.5)' }}>
          <div style={{ width: 560, maxHeight: '90vh', overflowY: 'auto', backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-lg)', padding: '1.75rem', boxShadow: '0 20px 40px rgba(0,0,0,0.2)' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.25rem', borderBottom: '1px solid var(--border)', paddingBottom: '0.85rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                <div
                  style={{
                    width: 44, height: 44, borderRadius: '50%',
                    backgroundColor: viewModalUser.role === 'SUPER_ADMIN' ? '#E11D48' : viewModalUser.role === 'RESTAURANT_OWNER' ? 'var(--primary)' : viewModalUser.role === 'RIDER' ? '#0EA5E9' : '#10B981',
                    color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center',
                    fontWeight: 800, fontSize: '1rem'
                  }}
                >
                  {viewModalUser.role === 'SUPER_ADMIN' ? <Shield size={22} /> : viewModalUser.role === 'RESTAURANT_OWNER' ? <Store size={22} /> : viewModalUser.role === 'RIDER' ? <Bike size={22} /> : <User size={22} />}
                </div>
                <div>
                  <h3 style={{ margin: 0, fontSize: '1.25rem', fontWeight: 800, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    {viewModalUser.username}
                    <span style={{ fontSize: '0.72rem', padding: '2px 8px', borderRadius: 4, textTransform: 'uppercase', backgroundColor: 'rgba(0,0,0,0.06)' }}>
                      #{viewModalUser.id}
                    </span>
                  </h3>
                  <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: 2 }}>{viewModalUser.full_name || 'No name provided'}</div>
                </div>
              </div>
              <button onClick={() => setViewModalUser(null)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--muted)' }}><X size={20} /></button>
            </div>

            {loadingDetails && (
              <div style={{ padding: '1rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.85rem' }}>Loading full profile...</div>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.85rem', marginBottom: '1.25rem' }}>
              <div style={{ backgroundColor: 'var(--bg)', padding: '0.75rem', borderRadius: 8 }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', textTransform: 'uppercase', fontWeight: 700 }}>Role & Authority</div>
                <div style={{ fontSize: '0.95rem', fontWeight: 800, color: '#E11D48', marginTop: 2 }}>{viewModalUser.role}</div>
              </div>
              <div style={{ backgroundColor: 'var(--bg)', padding: '0.75rem', borderRadius: 8 }}>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)', textTransform: 'uppercase', fontWeight: 700 }}>Account Status</div>
                <div style={{ fontSize: '0.95rem', fontWeight: 800, color: viewModalUser.is_deleted ? 'var(--muted)' : viewModalUser.is_active ? '#10B981' : '#E11D48', marginTop: 2 }}>
                  {viewModalUser.is_deleted ? 'Soft-deleted (Trash)' : viewModalUser.is_active ? 'Active' : 'Deactivated'}
                </div>
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', fontSize: '0.85rem', marginBottom: '1.25rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                <span style={{ color: 'var(--muted)' }}>Email</span>
                <span style={{ fontWeight: 600 }}>{viewModalUser.email || '—'}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                <span style={{ color: 'var(--muted)' }}>Phone</span>
                <span style={{ fontWeight: 600 }}>{viewModalUser.phone || '—'}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                <span style={{ color: 'var(--muted)' }}>Date Joined</span>
                <span style={{ fontWeight: 600 }}>{viewModalUser.date_joined ? new Date(viewModalUser.date_joined).toLocaleDateString() : '—'}</span>
              </div>

              {viewModalUser.restaurant && (
                <>
                  <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                    <span style={{ color: 'var(--muted)' }}>Restaurant</span>
                    <span style={{ fontWeight: 700 }}>{viewModalUser.restaurant.name}</span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                    <span style={{ color: 'var(--muted)' }}>Cuisine & Address</span>
                    <span style={{ fontWeight: 500 }}>{viewModalUser.restaurant.cuisine} · {viewModalUser.restaurant.address}</span>
                  </div>
                </>
              )}

              {viewModalUser.rider && (
                <>
                  <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                    <span style={{ color: 'var(--muted)' }}>Vehicle</span>
                    <span style={{ fontWeight: 700 }}>{viewModalUser.rider.vehicle_type} ({viewModalUser.rider.vehicle_number || 'N/A'})</span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                    <span style={{ color: 'var(--muted)' }}>Deliveries & Rating</span>
                    <span style={{ fontWeight: 600 }}>{viewModalUser.rider.total_completed_orders || 0} deliveries · ★ {viewModalUser.rider.rating || '5.0'}</span>
                  </div>
                </>
              )}

              {viewModalUser.customer && (
                <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                  <span style={{ color: 'var(--muted)' }}>Default Address</span>
                  <span style={{ fontWeight: 500 }}>{viewModalUser.customer.default_address || 'None'}</span>
                </div>
              )}
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', borderTop: '1px solid var(--border)', paddingTop: '1rem' }}>
              <button
                type="button"
                onClick={() => setViewModalUser(null)}
                style={{ padding: '0.55rem 1.25rem', border: '1px solid var(--border)', backgroundColor: 'transparent', borderRadius: 6, fontWeight: 600, cursor: 'pointer' }}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* RELEASE IDENTIFIERS MODAL */}
      {releaseModalUser && (
        <div style={{ position: 'fixed', inset: 0, zIndex: 1000, display: 'flex', alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.5)' }}>
          <div style={{ width: 440, maxWidth: '90%', backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-lg)', boxShadow: 'var(--shadow-xl)', padding: '1.5rem' }}>
            <h3 style={{ margin: '0 0 0.5rem', fontSize: '1.1rem', fontWeight: 800, color: '#DC2626' }}>
              Release User Identifiers
            </h3>
            <p style={{ fontSize: '0.85rem', color: 'var(--muted)', margin: '0 0 1rem' }}>
              Are you sure you want to release the identifiers for <strong>{releaseModalUser.name}</strong>?
              If the user has order/payment history, their identifiers will be anonymized while preserving historical records. If they have 0 history, the account will be permanently hard-deleted.
            </p>
            <div style={{ marginBottom: '1.25rem' }}>
              <label style={{ fontSize: '0.78rem', fontWeight: 700, display: 'block', marginBottom: '4px' }}>
                Reason for Release *
              </label>
              <textarea
                rows={2}
                value={releaseReason}
                onChange={(e) => setReleaseReason(e.target.value)}
                placeholder="Audit reason required..."
                style={{ width: '100%', padding: '8px 10px', borderRadius: 6, border: '1px solid var(--border)', fontSize: '0.85rem' }}
              />
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <button
                type="button"
                onClick={() => setReleaseModalUser(null)}
                style={{ padding: '7px 14px', borderRadius: 6, border: '1px solid var(--border)', background: 'transparent', cursor: 'pointer', fontSize: '0.82rem' }}
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={releasing || !releaseReason.trim()}
                onClick={() => handleReleaseIdentifiers(releaseModalUser.id, releaseReason)}
                style={{
                  padding: '7px 16px',
                  borderRadius: 6,
                  border: 'none',
                  background: '#DC2626',
                  color: '#fff',
                  fontWeight: 700,
                  cursor: releasing || !releaseReason.trim() ? 'not-allowed' : 'pointer',
                  fontSize: '0.82rem'
                }}
              >
                {releasing ? 'Releasing...' : 'Confirm Release'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
