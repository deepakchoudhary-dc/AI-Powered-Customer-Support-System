-- Database initialization script for Customer Support System
-- This script sets up the initial database structure and default data

-- Enable UUID extension for generating unique identifiers
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create custom types
DO $$ BEGIN
    CREATE TYPE user_role AS ENUM ('customer', 'agent', 'admin');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE user_status AS ENUM ('active', 'inactive', 'suspended');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE ticket_status AS ENUM ('open', 'in_progress', 'pending_customer', 'resolved', 'closed', 'cancelled');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE ticket_priority AS ENUM ('low', 'medium', 'high', 'urgent', 'critical');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE ticket_category AS ENUM ('technical', 'billing', 'account', 'product', 'general', 'complaint', 'feature_request');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE conversation_status AS ENUM ('active', 'paused', 'ended', 'transferred');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE conversation_type AS ENUM ('chat', 'email', 'phone', 'video');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE message_type AS ENUM ('text', 'image', 'file', 'system', 'ai_response', 'suggested_response');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE message_status AS ENUM ('sent', 'delivered', 'read', 'failed');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

-- Create indexes for better performance
-- These will be created after tables are created by SQLAlchemy

-- Function to update the updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Function to generate ticket numbers
CREATE OR REPLACE FUNCTION generate_ticket_number()
RETURNS TEXT AS $$
DECLARE
    counter INTEGER;
    ticket_number TEXT;
BEGIN
    -- Get the next sequence value
    SELECT COALESCE(MAX(CAST(SUBSTRING(ticket_number FROM 3) AS INTEGER)), 0) + 1
    INTO counter
    FROM tickets
    WHERE ticket_number ~ '^T-[0-9]+$';
    
    -- Format as T-XXXXXX
    ticket_number := 'T-' || LPAD(counter::TEXT, 6, '0');
    
    RETURN ticket_number;
END;
$$ LANGUAGE plpgsql;

-- Create initial admin user (will be created by the application)
-- This is just a reference for the structure

-- Performance optimization indexes
-- These will be added after table creation

-- Create audit log table for tracking changes
CREATE TABLE IF NOT EXISTS audit_log (
    id SERIAL PRIMARY KEY,
    table_name VARCHAR(100) NOT NULL,
    record_id INTEGER NOT NULL,
    action VARCHAR(20) NOT NULL, -- INSERT, UPDATE, DELETE
    old_values JSONB,
    new_values JSONB,
    changed_by INTEGER,
    changed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    ip_address INET,
    user_agent TEXT
);

-- Create system settings table
CREATE TABLE IF NOT EXISTS system_settings (
    id SERIAL PRIMARY KEY,
    key VARCHAR(100) UNIQUE NOT NULL,
    value TEXT,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Insert default system settings
INSERT INTO system_settings (key, value, description) VALUES
('system_name', 'AI Customer Support System', 'Name of the customer support system'),
('max_file_size', '10485760', 'Maximum file upload size in bytes (10MB)'),
('session_timeout', '3600', 'Session timeout in seconds (1 hour)'),
('rate_limit_requests', '100', 'Rate limit requests per minute'),
('ai_model_name', 'qwen:1.7b', 'AI model name for responses'),
('ai_confidence_threshold', '0.7', 'Minimum confidence threshold for AI responses'),
('ticket_auto_close_days', '30', 'Days after which resolved tickets are auto-closed'),
('max_chat_history', '100', 'Maximum chat messages to keep in history'),
('enable_ai_suggestions', 'true', 'Enable AI suggestions for agents'),
('enable_auto_assignment', 'true', 'Enable automatic ticket assignment')
ON CONFLICT (key) DO NOTHING;

-- Create notification templates table
CREATE TABLE IF NOT EXISTS notification_templates (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    subject VARCHAR(200) NOT NULL,
    body_text TEXT NOT NULL,
    body_html TEXT,
    variables JSONB, -- Available template variables
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Insert default notification templates
INSERT INTO notification_templates (name, subject, body_text, variables) VALUES
('ticket_created', 'Ticket Created - {{ticket_number}}', 
 'Dear {{customer_name}},\n\nYour support ticket {{ticket_number}} has been created.\n\nSubject: {{ticket_subject}}\n\nWe will respond within {{sla_time}}.\n\nBest regards,\nCustomer Support Team',
 '{"ticket_number": "Ticket number", "customer_name": "Customer name", "ticket_subject": "Ticket subject", "sla_time": "SLA response time"}'),
('ticket_assigned', 'Ticket Assigned - {{ticket_number}}', 
 'Dear {{customer_name}},\n\nYour ticket {{ticket_number}} has been assigned to {{agent_name}}.\n\nBest regards,\nCustomer Support Team',
 '{"ticket_number": "Ticket number", "customer_name": "Customer name", "agent_name": "Agent name"}'),
('ticket_resolved', 'Ticket Resolved - {{ticket_number}}', 
 'Dear {{customer_name}},\n\nYour ticket {{ticket_number}} has been resolved.\n\nResolution: {{resolution}}\n\nIf you are satisfied with the resolution, please rate your experience.\n\nBest regards,\nCustomer Support Team',
 '{"ticket_number": "Ticket number", "customer_name": "Customer name", "resolution": "Resolution details"}')
ON CONFLICT (name) DO NOTHING;

-- Create knowledge base table
CREATE TABLE IF NOT EXISTS knowledge_base (
    id SERIAL PRIMARY KEY,
    title VARCHAR(300) NOT NULL,
    content TEXT NOT NULL,
    category VARCHAR(100),
    tags TEXT[], -- Array of tags
    is_published BOOLEAN DEFAULT false,
    views_count INTEGER DEFAULT 0,
    helpful_votes INTEGER DEFAULT 0,
    created_by INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- Create FAQ table
CREATE TABLE IF NOT EXISTS faq (
    id SERIAL PRIMARY KEY,
    question VARCHAR(500) NOT NULL,
    answer TEXT NOT NULL,
    category VARCHAR(100),
    display_order INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Insert sample FAQ entries
INSERT INTO faq (question, answer, category, display_order) VALUES
('How do I reset my password?', 'You can reset your password by clicking the "Forgot Password" link on the login page and following the instructions sent to your email.', 'Account', 1),
('How do I contact support?', 'You can contact support through our chat system, create a support ticket, or call our support hotline during business hours.', 'General', 2),
('What are your business hours?', 'Our support team is available Monday through Friday, 9 AM to 6 PM EST. Emergency support is available 24/7 for critical issues.', 'General', 3),
('How do I update my profile information?', 'You can update your profile information by going to Settings > Profile and making the necessary changes.', 'Account', 4)
ON CONFLICT DO NOTHING;

-- Create performance indexes after tables are created by SQLAlchemy
-- These will be added by the application during startup

-- Grant permissions
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO postgres;
-- GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO postgres;

-- Create materialized view for analytics (will be refreshed periodically)
-- This would be created by the application for better performance

COMMIT;
