USE findit;

CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS items (
    item_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(120) NOT NULL,
    description TEXT,
    status ENUM('lost', 'found', 'resolved') NOT NULL DEFAULT 'lost',
    location VARCHAR(150),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_items_user
        FOREIGN KEY (user_id) REFERENCES users(user_id)
        ON DELETE CASCADE
);

INSERT INTO users (full_name, email) VALUES
    ('Aarav Sharma', 'aarav@example.com'),
    ('Meera Nair', 'meera@example.com');

INSERT INTO items (user_id, title, description, status, location) VALUES
    (1, 'Blue Backpack', '15-inch laptop sleeve and water bottle', 'lost', 'Main Library'),
    (2, 'Keys on Red Lanyard', 'House key and small brass key', 'found', 'Cafeteria');

SELECT
    i.item_id,
    i.title,
    i.status,
    i.location,
    u.full_name AS reported_by
FROM items i
JOIN users u ON i.user_id = u.user_id
ORDER BY i.created_at DESC;


CREATE TABLE IF NOT EXISTS objects (
    object_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    object_name VARCHAR(100) NOT NULL,
    category VARCHAR(100) DEFAULT 'general',
    UNIQUE KEY uq_user_object (user_id, object_name),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS cameras (
    camera_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    camera_name VARCHAR(100) NOT NULL,
    location_label VARCHAR(120) DEFAULT 'Desk',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS detections (
    detection_id INT AUTO_INCREMENT PRIMARY KEY,
    object_id INT NOT NULL,
    camera_id INT NOT NULL,
    track_id INT,
    confidence FLOAT NOT NULL,
    timestamp DATETIME NOT NULL,
    FOREIGN KEY (object_id) REFERENCES objects(object_id) ON DELETE CASCADE,
    FOREIGN KEY (camera_id) REFERENCES cameras(camera_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS snapshots (
    snapshot_id INT AUTO_INCREMENT PRIMARY KEY,
    detection_id INT NOT NULL,
    image_path VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (detection_id) REFERENCES detections(detection_id) ON DELETE CASCADE
);

INSERT IGNORE INTO users (user_id, full_name, email)
VALUES (1, 'Default User', 'user@findit.local');

INSERT IGNORE INTO cameras (camera_id, user_id, camera_name, location_label)
VALUES (1, 1, 'Webcam 0', 'Main Desk');
