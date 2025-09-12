const express = require('express');
const authController = require('../controllers/authController');
const { validate } = require('../../../shared/utils/validation');
const { userSchemas } = require('../../../shared/utils/validation');
const { authenticateToken, sensitiveOperationLimit } = require('../middleware/auth');

const router = express.Router();

// Public routes (no authentication required)

/**
 * @route   POST /api/auth/register
 * @desc    Register a new user
 * @access  Public
 */
router.post('/register', 
  validate(userSchemas.register),
  authController.register
);

/**
 * @route   POST /api/auth/login
 * @desc    Login user
 * @access  Public
 */
router.post('/login',
  validate(userSchemas.login),
  authController.login
);

/**
 * @route   POST /api/auth/verify-2fa
 * @desc    Verify two-factor authentication code
 * @access  Public (requires temp token)
 */
router.post('/verify-2fa',
  validate(Joi.object({
    tempToken: Joi.string().required(),
    code: Joi.string().length(6).pattern(/^[0-9]+$/).required()
  })),
  authController.verifyTwoFactor
);

/**
 * @route   GET /api/auth/verify-email/:token
 * @desc    Verify email address
 * @access  Public
 */
router.get('/verify-email/:token', authController.verifyEmail);

/**
 * @route   POST /api/auth/resend-verification
 * @desc    Resend email verification
 * @access  Public
 */
router.post('/resend-verification',
  validate(Joi.object({
    email: Joi.string().email().required()
  })),
  authController.resendVerification
);

/**
 * @route   POST /api/auth/forgot-password
 * @desc    Request password reset
 * @access  Public
 */
router.post('/forgot-password',
  validate(Joi.object({
    email: Joi.string().email().required()
  })),
  authController.forgotPassword
);

/**
 * @route   POST /api/auth/reset-password
 * @desc    Reset password with token
 * @access  Public
 */
router.post('/reset-password',
  validate(Joi.object({
    token: Joi.string().required(),
    newPassword: Joi.string().min(8).pattern(new RegExp('^(?=.*[a-z])(?=.*[A-Z])(?=.*[0-9])(?=.*[!@#\$%\^&\*])')).required()
  })),
  authController.resetPassword
);

// Protected routes (authentication required)

/**
 * @route   GET /api/auth/profile
 * @desc    Get current user profile
 * @access  Private
 */
router.get('/profile', authenticateToken, authController.getProfile);

/**
 * @route   POST /api/auth/change-password
 * @desc    Change user password
 * @access  Private
 */
router.post('/change-password',
  authenticateToken,
  sensitiveOperationLimit(),
  validate(Joi.object({
    currentPassword: Joi.string().required(),
    newPassword: Joi.string().min(8).pattern(new RegExp('^(?=.*[a-z])(?=.*[A-Z])(?=.*[0-9])(?=.*[!@#\$%\^&\*])')).required()
  })),
  authController.changePassword
);

/**
 * @route   POST /api/auth/setup-2fa
 * @desc    Setup two-factor authentication
 * @access  Private
 */
router.post('/setup-2fa',
  authenticateToken,
  sensitiveOperationLimit(),
  authController.setupTwoFactor
);

/**
 * @route   POST /api/auth/confirm-2fa
 * @desc    Confirm two-factor authentication setup
 * @access  Private
 */
router.post('/confirm-2fa',
  authenticateToken,
  validate(Joi.object({
    code: Joi.string().length(6).pattern(/^[0-9]+$/).required()
  })),
  authController.confirmTwoFactor
);

/**
 * @route   POST /api/auth/disable-2fa
 * @desc    Disable two-factor authentication
 * @access  Private
 */
router.post('/disable-2fa',
  authenticateToken,
  sensitiveOperationLimit(),
  validate(Joi.object({
    password: Joi.string().required(),
    code: Joi.string().length(6).pattern(/^[0-9]+$/).required()
  })),
  authController.disableTwoFactor
);

/**
 * @route   POST /api/auth/logout
 * @desc    Logout user (invalidate current session)
 * @access  Private
 */
router.post('/logout', authenticateToken, authController.logout);

/**
 * @route   POST /api/auth/logout-all
 * @desc    Logout from all devices (invalidate all sessions)
 * @access  Private
 */
router.post('/logout-all',
  authenticateToken,
  sensitiveOperationLimit(),
  authController.logoutAll
);

/**
 * @route   GET /api/auth/sessions
 * @desc    Get active user sessions
 * @access  Private
 */
router.get('/sessions', authenticateToken, async (req, res, next) => {
  try {
    const redisService = new (require('../services/redisService'))();
    const sessions = await redisService.getUserSessions(req.user.id);
    
    res.json({
      success: true,
      data: { sessions }
    });
  } catch (error) {
    next(error);
  }
});

/**
 * @route   DELETE /api/auth/sessions/:sessionId
 * @desc    Revoke specific session
 * @access  Private
 */
router.delete('/sessions/:sessionId',
  authenticateToken,
  sensitiveOperationLimit(),
  async (req, res, next) => {
    try {
      const redisService = new (require('../services/redisService'))();
      const { sessionId } = req.params;
      
      await redisService.deleteUserSession(req.user.id, sessionId);
      
      res.json({
        success: true,
        message: 'Session revoked successfully'
      });
    } catch (error) {
      next(error);
    }
  }
);

/**
 * @route   GET /api/auth/security-log
 * @desc    Get user security activity log
 * @access  Private
 */
router.get('/security-log', authenticateToken, async (req, res, next) => {
  try {
    // Implement security log retrieval
    // This would typically fetch from a security audit log
    
    const securityLog = [
      {
        action: 'login',
        timestamp: new Date(),
        ip: req.ip,
        userAgent: req.get('User-Agent'),
        success: true
      }
      // Add more security events
    ];
    
    res.json({
      success: true,
      data: { securityLog }
    });
  } catch (error) {
    next(error);
  }
});

/**
 * @route   POST /api/auth/refresh-token
 * @desc    Refresh JWT token
 * @access  Private
 */
router.post('/refresh-token', authenticateToken, async (req, res, next) => {
  try {
    // Generate new token
    const newToken = authController.generateToken(req.user);
    
    // Update session in Redis
    const redisService = new (require('../services/redisService'))();
    await redisService.setUserSession(req.user.id, newToken);
    
    res.json({
      success: true,
      data: { token: newToken }
    });
  } catch (error) {
    next(error);
  }
});

/**
 * @route   GET /api/auth/validate-token
 * @desc    Validate current token
 * @access  Private
 */
router.get('/validate-token', authenticateToken, (req, res) => {
  res.json({
    success: true,
    data: {
      valid: true,
      user: {
        id: req.user.id,
        email: req.user.email,
        role: req.user.role,
        emailVerified: req.user.emailVerified
      }
    }
  });
});

module.exports = router;