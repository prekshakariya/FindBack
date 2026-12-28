-- FindBack database schema (MySQL 5.7+ / MariaDB 10.3+)
CREATE DATABASE IF NOT EXISTS findback CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE findback;

CREATE TABLE users (
    user_id        INT AUTO_INCREMENT PRIMARY KEY,
    name           VARCHAR(100) NOT NULL,
    email          VARCHAR(150) NOT NULL,
    phone          VARCHAR(20) NULL,
    password_hash  VARCHAR(255) NOT NULL,
    role           ENUM('owner','finder','admin') NOT NULL DEFAULT 'owner',
    status         ENUM('active','suspended') NOT NULL DEFAULT 'active',
    trust_points   INT NOT NULL DEFAULT 0,
    upi_id         VARCHAR(100) NULL,
    failed_logins  INT NOT NULL DEFAULT 0,
    locked_until   DATETIME NULL,
    created_at     DATETIME NOT NULL,
    UNIQUE (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE items (
    item_id      INT AUTO_INCREMENT PRIMARY KEY,
    tracking_id  VARCHAR(20) NOT NULL,
    user_id      INT NOT NULL,
    type         ENUM('lost','found') NOT NULL,
    item_name    VARCHAR(150) NOT NULL,
    category     VARCHAR(100) NOT NULL,
    description  TEXT NOT NULL,
    event_at     DATETIME NULL,
    location     VARCHAR(255) NOT NULL,
    latitude     DECIMAL(9,6) NULL,
    longitude    DECIMAL(9,6) NULL,
    status       ENUM('active','matched','recovered','closed') NOT NULL DEFAULT 'active',
    created_at   DATETIME NOT NULL,
    UNIQUE (tracking_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE INDEX idx_items_type_status ON items (type, status);
CREATE INDEX idx_items_user ON items (user_id);

CREATE TABLE item_images (
    image_id    INT AUTO_INCREMENT PRIMARY KEY,
    item_id     INT NOT NULL,
    file_path   VARCHAR(255) NOT NULL,
    mime_type   VARCHAR(50) NOT NULL,
    features    TEXT NULL,
    created_at  DATETIME NOT NULL,
    FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE INDEX idx_images_item ON item_images (item_id);

-- Private ownership clues: never joined into public queries; answers are AES-256-GCM encrypted + keyed-HMAC'd.
CREATE TABLE item_private_clues (
    clue_id        INT AUTO_INCREMENT PRIMARY KEY,
    item_id        INT NOT NULL,
    slot           INT NOT NULL,
    clue_type      ENUM('mcq','text') NOT NULL,
    question       VARCHAR(255) NOT NULL,
    answer_cipher  TEXT NOT NULL,
    answer_hmac    CHAR(64) NOT NULL,
    created_at     DATETIME NOT NULL,
    UNIQUE (item_id, slot),
    FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE ai_matches (
    match_id        INT AUTO_INCREMENT PRIMARY KEY,
    lost_item_id    INT NOT NULL,
    found_item_id   INT NOT NULL,
    image_score     DECIMAL(5,2) NULL,
    text_score      DECIMAL(5,2) NOT NULL,
    location_score  DECIMAL(5,2) NOT NULL,
    total_score     DECIMAL(5,2) NOT NULL,
    distance_km     DECIMAL(7,2) NULL,
    status          ENUM('potential','verified','locked','restricted','recovered') NOT NULL DEFAULT 'potential',
    created_at      DATETIME NOT NULL,
    UNIQUE (lost_item_id, found_item_id),
    FOREIGN KEY (lost_item_id) REFERENCES items(item_id),
    FOREIGN KEY (found_item_id) REFERENCES items(item_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE verifications (
    verification_id  INT AUTO_INCREMENT PRIMARY KEY,
    match_id         INT NOT NULL,
    claimant_id      INT NOT NULL,
    attempt_count    INT NOT NULL DEFAULT 0,
    max_attempts     INT NOT NULL DEFAULT 1,
    status           ENUM('pending','passed','failed','admin_cleared') NOT NULL DEFAULT 'pending',
    challenge_json   TEXT NOT NULL,
    mcq_passed       TINYINT NULL,
    text_passed      TINYINT NULL,
    started_at       DATETIME NOT NULL,
    completed_at     DATETIME NULL,
    UNIQUE (match_id),
    FOREIGN KEY (match_id) REFERENCES ai_matches(match_id),
    FOREIGN KEY (claimant_id) REFERENCES users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE messages (
    message_id    INT AUTO_INCREMENT PRIMARY KEY,
    match_id      INT NOT NULL,
    sender_id     INT NOT NULL,
    message_text  TEXT NOT NULL,
    sent_at       DATETIME NOT NULL,
    FOREIGN KEY (match_id) REFERENCES ai_matches(match_id),
    FOREIGN KEY (sender_id) REFERENCES users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE INDEX idx_messages_match ON messages (match_id, message_id);

CREATE TABLE handovers (
    handover_id     INT AUTO_INCREMENT PRIMARY KEY,
    match_id        INT NOT NULL,
    meetup_location VARCHAR(255) NULL,
    proposed_by     INT NULL,
    status          ENUM('pending','completed','cancelled') NOT NULL DEFAULT 'pending',
    reward_amount   DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    reward_method   ENUM('none','upi','cash') NOT NULL DEFAULT 'none',
    reward_upi      VARCHAR(100) NULL,
    reward_utr      VARCHAR(64) NULL,
    reward_status   ENUM('none','pending','paid') NOT NULL DEFAULT 'none',
    confirmed_by    INT NULL,
    confirmed_at    DATETIME NULL,
    created_at      DATETIME NOT NULL,
    UNIQUE (match_id),
    FOREIGN KEY (match_id) REFERENCES ai_matches(match_id),
    FOREIGN KEY (proposed_by) REFERENCES users(user_id),
    FOREIGN KEY (confirmed_by) REFERENCES users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE admin_reviews (
    review_id        INT AUTO_INCREMENT PRIMARY KEY,
    verification_id  INT NOT NULL,
    admin_id         INT NULL,
    decision         ENUM('pending','restricted','cleared') NOT NULL DEFAULT 'pending',
    reason           VARCHAR(255) NOT NULL,
    notes            TEXT NULL,
    created_at       DATETIME NOT NULL,
    decided_at       DATETIME NULL,
    FOREIGN KEY (verification_id) REFERENCES verifications(verification_id),
    FOREIGN KEY (admin_id) REFERENCES users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE audit_logs (
    log_id      INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NULL,
    action      VARCHAR(60) NOT NULL,
    details     TEXT NOT NULL,
    severity    ENUM('info','success','warning','danger') NOT NULL DEFAULT 'info',
    ip_address  VARCHAR(45) NULL,
    created_at  DATETIME NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE INDEX idx_audit_created ON audit_logs (created_at);

CREATE TABLE password_resets (
    reset_id    INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NOT NULL,
    otp_hash    VARCHAR(255) NOT NULL,
    expires_at  DATETIME NOT NULL,
    used        TINYINT NOT NULL DEFAULT 0,
    attempts    INT NOT NULL DEFAULT 0,
    created_at  DATETIME NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE notifications (
    notification_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id         INT NOT NULL,
    match_id        INT NULL,
    title           VARCHAR(150) NOT NULL,
    message         TEXT NOT NULL,
    link_view       VARCHAR(30) NOT NULL DEFAULT 'dashboard',
    is_read         TINYINT NOT NULL DEFAULT 0,
    created_at      DATETIME NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE INDEX idx_notifications_user ON notifications (user_id, is_read, notification_id);

CREATE TABLE cashback_rewards (
    reward_id     INT AUTO_INCREMENT PRIMARY KEY,
    user_id       INT NOT NULL,
    owner_id      INT NULL,
    match_id      INT NULL,
    points_used   INT NOT NULL,
    rate_per_pt   DECIMAL(5,2) NOT NULL,
    tier_name     VARCHAR(20) NOT NULL,
    amount_inr    DECIMAL(10,2) NOT NULL,
    upi_id        VARCHAR(100) NOT NULL,
    utr_ref       VARCHAR(64) NULL,
    status        ENUM('pending','paid','rejected') NOT NULL DEFAULT 'pending',
    admin_id      INT NULL,
    notes         TEXT NULL,
    created_at    DATETIME NOT NULL,
    paid_at       DATETIME NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (owner_id) REFERENCES users(user_id),
    FOREIGN KEY (match_id) REFERENCES ai_matches(match_id),
    FOREIGN KEY (admin_id) REFERENCES users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE INDEX idx_cashback_user ON cashback_rewards (user_id, status);
CREATE INDEX idx_cashback_owner ON cashback_rewards (owner_id, status);

-- ---------- Sample data: Preksha (Owner) and Prem (Finder) wallet scenario ----------
-- Logins: admin@findback.in / FindBack@Admin123 | prem@example.com / FindBack@123 | preksha@example.com / FindBack@123
INSERT INTO users (user_id, name, email, phone, password_hash, role, status, trust_points, created_at) VALUES
(1, 'FindBack Administrator', 'admin@findback.in', NULL, '$2y$10$CZuk5PUBA905kdHn5tIdHen7IqYQjtSyIM7IkKFinphC0CQLxKPum', 'admin', 'active', 0, '2026-12-01 09:00:00'),
(2, 'Prem', 'prem@example.com', NULL, '$2y$10$T0vZR378usQIpiOcSVn1iehB.0Ad4A2UsQgn6ICFmfqg39RvCu42q', 'finder', 'active', 0, '2026-12-01 09:05:00'),
(3, 'Preksha', 'preksha@example.com', NULL, '$2y$10$QP74zeVjiPVzfjD9UoqZrOR.eRrRx0XbMb3.n7hmLDZNY.mIABns2', 'owner', 'active', 450, '2026-12-01 09:10:00');

INSERT INTO items (item_id, tracking_id, user_id, type, item_name, category, description, event_at, location, latitude, longitude, status, created_at) VALUES
(1, 'FB-2026-8840', 3, 'lost', 'Black Leather Wallet', 'Wallet / Purse', 'Black leather wallet with a plain exterior.', '2026-12-14 17:30:00', 'GLS University, Ahmedabad', 23.036500, 72.561100, 'active', '2026-12-14 18:00:00'),
(2, 'FB-2026-8841', 2, 'found', 'Black Leather Wallet', 'Wallet / Purse', 'Black leather wallet found near the public walkway.', '2026-12-14 19:10:00', 'Vijay Cross Road, Navrangpura, Ahmedabad', 23.041800, 72.553200, 'active', '2026-12-14 19:30:00');

INSERT INTO item_images (image_id, item_id, file_path, mime_type, features, created_at) VALUES
(1, 1, 'seed_lost_wallet.jpg', 'image/jpeg', NULL, '2026-12-14 18:00:00'),
(2, 2, 'seed_found_wallet.jpg', 'image/jpeg', NULL, '2026-12-14 19:30:00');

INSERT INTO item_private_clues (item_id, slot, clue_type, question, answer_cipher, answer_hmac, created_at) VALUES
(1, 1, 'mcq', 'What is the inner lining or inside pattern of your item?', 'R9uw5A6beEq9ImFSSgHE+E/jbdc9DVtUdfpkPxafxwwl6m8jTCRqeWkms3mp1Q==', 'b557d2fdda5407a3571b60245fe25fbfa8984dd321f8603273de32415ccb1306', '2026-12-14 18:00:00'),
(1, 2, 'mcq', 'Where is the small external physical mark on your item?', 'FkyHfPWrHwrb/3pGcGjWifNMZc03udtkF6ZajytIpw2ngErr9MBuzsQOUTy8V1aXLM6IIoPFqdwr3D8=', 'dae2fef274973d5e6fe9bf536dba54b9b960f427ac8a8cea2106aeb0bc73b356', '2026-12-14 18:00:00'),
(1, 3, 'mcq', 'Which personal item is enclosed inside or attached to it?', 'OO6sAk3XaEVKadXsZ5KYMB7s3kZFfOdtgfwqIkbDYi80kabHKV9+gQd0KOUBd7/IZKRCHXW4/4/udw==', '7e1bc5dc63eee55525d0a539e23c8fef1edba59bedaa2e396388521a912b79d4', '2026-12-14 18:00:00'),
(1, 4, 'text', 'Describe one additional unique detail, card, or mark not listed above.', 'wKAWUzCq8RujIrmrdAXfQkAqaU0PojQ5/0IAFxOKQgcl2HHyNY1LR0bwdn0ns4u9', '56858216a941470ee99c80405e147859620309bbcce5dabf058f29f9a115f8a1', '2026-12-14 18:00:00');

INSERT INTO ai_matches (match_id, lost_item_id, found_item_id, image_score, text_score, location_score, total_score, distance_km, status, created_at) VALUES
(1, 1, 2, 84.00, 90.00, 90.00, 87.00, 1.18, 'potential', '2026-12-14 19:30:05');

INSERT INTO audit_logs (user_id, action, details, severity, ip_address, created_at) VALUES
(3, 'LOST_REPORT', 'Lost report submitted. Tracking ID FB-2026-8840. Private clues stored encrypted.', 'success', '127.0.0.1', '2026-12-14 18:00:00'),
(2, 'FOUND_REPORT', 'Found report submitted. Tracking ID FB-2026-8841.', 'success', '127.0.0.1', '2026-12-14 19:30:00'),
(NULL, 'AI_MATCH', 'Potential match FB-2026-8840 <-> FB-2026-8841 scored 87.0% (suggestion only, not proof of ownership).', 'info', NULL, '2026-12-14 19:30:05');
