const express = require('express');
const router = express.Router();
const multer = require('multer');
const path = require('path');
const fs = require('fs');
const { uploadSyllabus } = require('../controllers/syllabusController');

// Ensure uploads directory exists
const uploadDir = path.join(__dirname, '../uploads');
if (!fs.existsSync(uploadDir)) {
  fs.mkdirSync(uploadDir, { recursive: true });
  console.log('Created uploads directory:', uploadDir);
}

// Set up multer with file filter and limits
const storage = multer.diskStorage({
  destination: function (req, file, cb) {
    cb(null, uploadDir);
  },
  filename: function (req, file, cb) {
    const uniqueSuffix = Date.now() + '-' + Math.round(Math.random() * 1E9);
    cb(null, uniqueSuffix + path.extname(file.originalname));
  }
});

const fileFilter = (req, file, cb) => {
  console.log('File being processed:', file);
  if (file.mimetype === 'application/pdf') {
    cb(null, true);
  } else {
    cb(new Error('Only PDF files are allowed'), false);
  }
};

const upload = multer({ 
  storage,
  fileFilter,
  limits: { fileSize: 10 * 1024 * 1024 } // 10MB limit
});

// Add request logging middleware
router.use((req, res, next) => {
  console.log(`[${new Date().toISOString()}] ${req.method} ${req.url}`);
  console.log('Headers:', JSON.stringify(req.headers, null, 2));
  next();
});

// Route with error handling
router.post('/upload', (req, res, next) => {
  // Log the incoming request details
  console.log('Incoming request headers:', req.headers);
  console.log('Content-Type:', req.headers['content-type']);
  
  // Handle the file upload
  upload.single('syllabus')(req, res, (err) => {
    if (err) {
      console.error('Multer Error:', err);
      return res.status(400).json({ 
        message: 'Upload failed', 
        error: err.message 
      });
    }
    
    if (!req.file) {
      console.log('No file was uploaded. Request body:', req.body);
      return res.status(400).json({ 
        message: 'No file uploaded',
        receivedData: {
          body: req.body,
          files: req.files,
          file: req.file
        }
      });
    }
    
    console.log('File uploaded successfully:', req.file);
    next();
  });
}, uploadSyllabus);

module.exports = router;
