const jwt = require('jsonwebtoken');
const { User } = require('../../../shared/models');
const RedisService = require('../services/redisService');
const logger = require('../utils/logger');

class AuthMiddleware {
  constructor() {
    this.redisService = new RedisService();
  }

  // Authenticate JWT token
  authenticateToken = async (req, res, next) => {
    try {
      const authHeader = req.headers.authorization;
      const token = authHeader && authHeader.split(' ')[1]; // Bearer TOKEN

      if (!token) {
        return res.status(401).json({
          success: false,
          message: 'Access token required'
        });
      }

      // Verify JWT token
      const decoded = jwt.verify(token, process.env.JWT_SECRET);

      // Check if token is blacklisted or session exists
      const sessionExists = await this.redisService.checkUserSession(decoded.userId, token);
      if (!sessionExists) {
        return res.status(401).json({
          success: false,
          message: 'Invalid or expired token'
        });
      }

      // Get user from database
      const user = await User.findByPk(decoded.userId);
      if (!user || !user.isActive) {
        return res.status(401).json({
          success: false,
          message: 'User not found or inactive'
        });
      }

      // Attach user and token to request
      req.user = user;
      req.token = token;
      
      next();
    } catch (error) {
      if (error.name === 'JsonWebTokenError') {
        return res.status(401).json({
          success: false,
          message: 'Invalid token'
        });
      }
      
      if (error.name === 'TokenExpiredError') {
        return res.status(401).json({
          success: false,
          message: 'Token expired'
        });
      }

      logger.error('Authentication error:', error);
      return res.status(500).json({
        success: false,
        message: 'Authentication failed'
      });
    }
  };

  // Authorize specific roles
  authorizeRoles = (...roles) => {
    return (req, res, next) => {
      if (!req.user) {
        return res.status(401).json({
          success: false,
          message: 'Authentication required'
        });
      }

      if (!roles.includes(req.user.role)) {
        return res.status(403).json({
          success: false,
          message: 'Insufficient permissions'
        });
      }

      next();
    };
  };

  // Check if user owns resource or has admin role
  authorizeOwnerOrAdmin = (userIdField = 'userId') => {
    return (req, res, next) => {
      if (!req.user) {
        return res.status(401).json({
          success: false,
          message: 'Authentication required'
        });
      }

      const resourceUserId = req.params[userIdField] || req.body[userIdField];
      const isOwner = req.user.id === resourceUserId;
      const isAdmin = req.user.role === 'admin';

      if (!isOwner && !isAdmin) {
        return res.status(403).json({
          success: false,
          message: 'Access denied'
        });
      }

      next();
    };
  };

  // Check if user belongs to same institution or has admin role
  authorizeInstitution = async (req, res, next) => {
    try {
      if (!req.user) {
        return res.status(401).json({
          success: false,
          message: 'Authentication required'
        });
      }

      // Admin can access all institutions
      if (req.user.role === 'admin') {
        return next();
      }

      const targetInstitutionId = req.params.institutionId || req.body.institutionId;
      
      if (req.user.institutionId !== targetInstitutionId) {
        return res.status(403).json({
          success: false,
          message: 'Access denied - different institution'
        });
      }

      next();
    } catch (error) {
      logger.error('Institution authorization error:', error);
      return res.status(500).json({
        success: false,
        message: 'Authorization failed'
      });
    }
  };

  // Check if email is verified
  requireEmailVerification = (req, res, next) => {
    if (!req.user) {
      return res.status(401).json({
        success: false,
        message: 'Authentication required'
      });
    }

    if (!req.user.emailVerified) {
      return res.status(403).json({
        success: false,
        message: 'Email verification required'
      });
    }

    next();
  };

  // Optional authentication (doesn't fail if no token)
  optionalAuth = async (req, res, next) => {
    try {
      const authHeader = req.headers.authorization;
      const token = authHeader && authHeader.split(' ')[1];

      if (!token) {
        return next();
      }

      const decoded = jwt.verify(token, process.env.JWT_SECRET);
      const sessionExists = await this.redisService.checkUserSession(decoded.userId, token);
      
      if (sessionExists) {
        const user = await User.findByPk(decoded.userId);
        if (user && user.isActive) {
          req.user = user;
          req.token = token;
        }
      }

      next();
    } catch (error) {
      // Ignore authentication errors for optional auth
      next();
    }
  };

  // Rate limiting for sensitive operations
  sensitiveOperationLimit = (windowMs = 15 * 60 * 1000, maxAttempts = 3) => {
    const attempts = new Map();

    return (req, res, next) => {
      const key = `${req.ip}-${req.user?.id || 'anonymous'}`;
      const now = Date.now();
      const windowStart = now - windowMs;

      // Clean old attempts
      const userAttempts = attempts.get(key) || [];
      const recentAttempts = userAttempts.filter(timestamp => timestamp > windowStart);

      if (recentAttempts.length >= maxAttempts) {
        return res.status(429).json({
          success: false,
          message: 'Too many attempts. Please try again later.',
          retryAfter: Math.ceil((recentAttempts[0] + windowMs - now) / 1000)
        });
      }

      // Record this attempt
      recentAttempts.push(now);
      attempts.set(key, recentAttempts);

      next();
    };
  };

  // API key authentication for external services
  authenticateApiKey = async (req, res, next) => {
    try {
      const apiKey = req.headers['x-api-key'];

      if (!apiKey) {
        return res.status(401).json({
          success: false,
          message: 'API key required'
        });
      }

      // Validate API key (implement your API key validation logic)
      const isValidApiKey = await this.validateApiKey(apiKey);
      
      if (!isValidApiKey) {
        return res.status(401).json({
          success: false,
          message: 'Invalid API key'
        });
      }

      req.apiKey = apiKey;
      next();
    } catch (error) {
      logger.error('API key authentication error:', error);
      return res.status(500).json({
        success: false,
        message: 'API key authentication failed'
      });
    }
  };

  // Validate API key (implement based on your requirements)
  async validateApiKey(apiKey) {
    // This is a placeholder - implement your API key validation logic
    // You might store API keys in database or environment variables
    const validApiKeys = process.env.VALID_API_KEYS?.split(',') || [];
    return validApiKeys.includes(apiKey);
  }

  // Check if user has specific permission
  hasPermission = (permission) => {
    return (req, res, next) => {
      if (!req.user) {
        return res.status(401).json({
          success: false,
          message: 'Authentication required'
        });
      }

      // Define role-based permissions
      const rolePermissions = {
        admin: ['*'], // Admin has all permissions
        educator: [
          'content:read',
          'content:create',
          'content:update',
          'student:read',
          'assessment:read',
          'assessment:create',
          'achievement:verify'
        ],
        enterprise: [
          'content:read',
          'employee:read',
          'employee:manage',
          'analytics:read',
          'training:manage'
        ],
        student: [
          'content:read',
          'achievement:create',
          'assessment:submit',
          'profile:update'
        ]
      };

      const userPermissions = rolePermissions[req.user.role] || [];
      const hasPermission = userPermissions.includes('*') || userPermissions.includes(permission);

      if (!hasPermission) {
        return res.status(403).json({
          success: false,
          message: `Permission denied: ${permission} required`
        });
      }

      next();
    };
  };
}

module.exports = new AuthMiddleware();