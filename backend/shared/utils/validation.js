const Joi = require('joi');

// Common validation schemas
const commonSchemas = {
  uuid: Joi.string().uuid().required(),
  email: Joi.string().email().lowercase().required(),
  password: Joi.string().min(8).pattern(new RegExp('^(?=.*[a-z])(?=.*[A-Z])(?=.*[0-9])(?=.*[!@#\$%\^&\*])')).required(),
  name: Joi.string().min(2).max(100).required(),
  phone: Joi.string().pattern(/^[+]?[1-9][\d]{0,15}$/).optional(),
  url: Joi.string().uri().optional(),
  coordinates: Joi.object({
    latitude: Joi.number().min(-90).max(90).required(),
    longitude: Joi.number().min(-180).max(180).required()
  }),
  dateRange: Joi.object({
    startDate: Joi.date().required(),
    endDate: Joi.date().greater(Joi.ref('startDate')).required()
  }),
  pagination: Joi.object({
    page: Joi.number().integer().min(1).default(1),
    limit: Joi.number().integer().min(1).max(100).default(10),
    orderBy: Joi.string().default('createdAt'),
    orderDirection: Joi.string().valid('ASC', 'DESC').default('DESC')
  })
};

// User validation schemas
const userSchemas = {
  register: Joi.object({
    email: commonSchemas.email,
    password: commonSchemas.password,
    name: commonSchemas.name,
    role: Joi.string().valid('student', 'educator', 'admin', 'enterprise').default('student'),
    institutionId: Joi.string().uuid().optional(),
    phone: commonSchemas.phone,
    dateOfBirth: Joi.date().max('now').optional(),
    city: Joi.string().max(100).optional(),
    state: Joi.string().max(100).optional(),
    preferredLanguage: Joi.string().valid('english', 'hindi', 'punjabi', 'tamil', 'bengali', 'gujarati', 'marathi', 'telugu', 'kannada', 'malayalam').default('english'),
    learningStyle: Joi.string().valid('visual', 'auditory', 'kinesthetic', 'mixed').default('mixed')
  }),

  login: Joi.object({
    email: commonSchemas.email,
    password: Joi.string().required()
  }),

  updateProfile: Joi.object({
    name: commonSchemas.name.optional(),
    phone: commonSchemas.phone,
    dateOfBirth: Joi.date().max('now').optional(),
    city: Joi.string().max(100).optional(),
    state: Joi.string().max(100).optional(),
    preferredLanguage: Joi.string().valid('english', 'hindi', 'punjabi', 'tamil', 'bengali', 'gujarati', 'marathi', 'telugu', 'kannada', 'malayalam').optional(),
    learningStyle: Joi.string().valid('visual', 'auditory', 'kinesthetic', 'mixed').optional(),
    profilePictureUrl: commonSchemas.url
  }),

  updatePreferences: Joi.object({
    learningPreferences: Joi.object({
      difficultyPreference: Joi.string().valid('easy', 'medium', 'hard', 'adaptive').optional(),
      contentPace: Joi.string().valid('slow', 'medium', 'fast').optional(),
      gamificationLevel: Joi.string().valid('low', 'medium', 'high').optional(),
      collaborationPreference: Joi.string().valid('individual', 'moderate', 'high').optional()
    }).optional(),
    notificationSettings: Joi.object({
      emailNotifications: Joi.boolean().optional(),
      pushNotifications: Joi.boolean().optional(),
      weeklyReports: Joi.boolean().optional(),
      achievementAlerts: Joi.boolean().optional()
    }).optional(),
    privacySettings: Joi.object({
      profileVisibility: Joi.string().valid('public', 'institution', 'private').optional(),
      shareAchievements: Joi.boolean().optional(),
      shareProgress: Joi.boolean().optional(),
      dataCollection: Joi.boolean().optional()
    }).optional()
  })
};

// Content validation schemas
const contentSchemas = {
  create: Joi.object({
    title: Joi.string().min(5).max(500).required(),
    description: Joi.string().max(2000).optional(),
    contentType: Joi.string().valid('lesson', 'challenge', 'assessment', 'project', 'simulation').required(),
    difficultyLevel: Joi.number().integer().min(1).max(10).required(),
    estimatedDuration: Joi.number().integer().min(1).max(480).optional(), // max 8 hours
    learningObjectives: Joi.array().items(Joi.string().max(200)).min(1).required(),
    geographicData: Joi.object({
      regions: Joi.array().items(Joi.string()).optional(),
      states: Joi.array().items(Joi.string()).optional(),
      ecosystemTypes: Joi.array().items(Joi.string()).optional()
    }).optional(),
    seasonalData: Joi.object({
      seasons: Joi.array().items(Joi.string().valid('spring', 'summer', 'monsoon', 'autumn', 'winter')).optional(),
      months: Joi.array().items(Joi.number().integer().min(1).max(12)).optional()
    }).optional(),
    culturalContext: Joi.object({
      traditions: Joi.array().items(Joi.string()).optional(),
      festivals: Joi.array().items(Joi.string()).optional(),
      localPractices: Joi.array().items(Joi.string()).optional()
    }).optional(),
    tags: Joi.array().items(Joi.string().max(50)).max(10).optional(),
    contentBody: Joi.string().min(10).required()
  }),

  update: Joi.object({
    title: Joi.string().min(5).max(500).optional(),
    description: Joi.string().max(2000).optional(),
    difficultyLevel: Joi.number().integer().min(1).max(10).optional(),
    estimatedDuration: Joi.number().integer().min(1).max(480).optional(),
    learningObjectives: Joi.array().items(Joi.string().max(200)).min(1).optional(),
    tags: Joi.array().items(Joi.string().max(50)).max(10).optional(),
    contentBody: Joi.string().min(10).optional(),
    isActive: Joi.boolean().optional()
  }),

  search: Joi.object({
    query: Joi.string().min(2).max(100).optional(),
    contentType: Joi.string().valid('lesson', 'challenge', 'assessment', 'project', 'simulation').optional(),
    difficultyLevel: Joi.number().integer().min(1).max(10).optional(),
    tags: Joi.array().items(Joi.string()).optional(),
    region: Joi.string().optional(),
    season: Joi.string().valid('spring', 'summer', 'monsoon', 'autumn', 'winter').optional(),
    ...commonSchemas.pagination
  })
};

// Achievement validation schemas
const achievementSchemas = {
  create: Joi.object({
    achievementType: Joi.string().valid('tree_planting', 'waste_segregation', 'energy_saving', 'water_conservation', 'knowledge_mastery').required(),
    title: Joi.string().min(5).max(255).required(),
    description: Joi.string().max(1000).optional(),
    environmentalImpact: Joi.object({
      treesPlanted: Joi.number().integer().min(0).when('..achievementType', { is: 'tree_planting', then: Joi.required() }),
      wasteAmount: Joi.number().min(0).when('..achievementType', { is: 'waste_segregation', then: Joi.required() }),
      energyAmount: Joi.number().min(0).when('..achievementType', { is: 'energy_saving', then: Joi.required() }),
      waterAmount: Joi.number().min(0).when('..achievementType', { is: 'water_conservation', then: Joi.required() })
    }).required(),
    verificationData: Joi.object({
      images: Joi.array().items(Joi.string().uri()).optional(),
      location: commonSchemas.coordinates.optional(),
      timestamp: Joi.date().optional(),
      sensorData: Joi.object().optional(),
      witnesses: Joi.array().items(Joi.string().uuid()).optional()
    }).optional()
  }),

  verify: Joi.object({
    verificationStatus: Joi.string().valid('verified', 'rejected').required(),
    verificationNotes: Joi.string().max(500).optional(),
    blockchainHash: Joi.string().length(66).optional(),
    nftTokenId: Joi.string().max(100).optional()
  })
};

// IoT sensor validation schemas
const iotSchemas = {
  registerSensor: Joi.object({
    sensorId: Joi.string().alphanum().min(5).max(50).required(),
    sensorType: Joi.string().valid('air_quality', 'water_quality', 'soil_moisture', 'temperature', 'humidity', 'noise_level').required(),
    location: commonSchemas.coordinates.required(),
    institutionId: Joi.string().uuid().optional(),
    metadata: Joi.object({
      model: Joi.string().optional(),
      manufacturer: Joi.string().optional(),
      installationDate: Joi.date().optional(),
      calibrationInterval: Joi.number().integer().min(1).optional() // days
    }).optional()
  }),

  sensorData: Joi.object({
    sensorId: Joi.string().required(),
    timestamp: Joi.date().default(() => new Date()),
    data: Joi.object({
      value: Joi.number().required(),
      unit: Joi.string().required(),
      quality: Joi.string().valid('good', 'moderate', 'poor', 'hazardous').optional(),
      batteryLevel: Joi.number().min(0).max(100).optional(),
      signalStrength: Joi.number().min(-100).max(0).optional()
    }).required()
  })
};

// Assessment validation schemas
const assessmentSchemas = {
  submit: Joi.object({
    contentId: commonSchemas.uuid,
    assessmentType: Joi.string().valid('quiz', 'project', 'practical', 'peer_review').required(),
    responses: Joi.object().required(),
    timeSpent: Joi.number().integer().min(0).optional(), // seconds
    metadata: Joi.object({
      deviceType: Joi.string().optional(),
      browserInfo: Joi.string().optional(),
      startTime: Joi.date().optional(),
      endTime: Joi.date().optional()
    }).optional()
  }),

  grade: Joi.object({
    score: Joi.number().min(0).required(),
    maxScore: Joi.number().min(0).required(),
    feedback: Joi.object({
      overall: Joi.string().max(1000).optional(),
      detailed: Joi.array().items(Joi.object({
        question: Joi.string().required(),
        feedback: Joi.string().required(),
        score: Joi.number().min(0).required()
      })).optional()
    }).optional(),
    passed: Joi.boolean().required()
  })
};

// Validation middleware
const validate = (schema, property = 'body') => {
  return (req, res, next) => {
    const { error, value } = schema.validate(req[property], {
      abortEarly: false,
      allowUnknown: false,
      stripUnknown: true
    });

    if (error) {
      const errorDetails = error.details.map(detail => ({
        field: detail.path.join('.'),
        message: detail.message,
        value: detail.context?.value
      }));

      return res.status(400).json({
        success: false,
        message: 'Validation failed',
        errors: errorDetails
      });
    }

    req[property] = value;
    next();
  };
};

// Custom validation functions
const customValidators = {
  isValidIndianState: (value) => {
    const indianStates = [
      'Andhra Pradesh', 'Arunachal Pradesh', 'Assam', 'Bihar', 'Chhattisgarh',
      'Goa', 'Gujarat', 'Haryana', 'Himachal Pradesh', 'Jharkhand', 'Karnataka',
      'Kerala', 'Madhya Pradesh', 'Maharashtra', 'Manipur', 'Meghalaya', 'Mizoram',
      'Nagaland', 'Odisha', 'Punjab', 'Rajasthan', 'Sikkim', 'Tamil Nadu',
      'Telangana', 'Tripura', 'Uttar Pradesh', 'Uttarakhand', 'West Bengal',
      'Delhi', 'Chandigarh', 'Puducherry'
    ];
    return indianStates.includes(value);
  },

  isValidEnvironmentalAction: (achievementType, environmentalImpact) => {
    const requiredFields = {
      'tree_planting': ['treesPlanted'],
      'waste_segregation': ['wasteAmount'],
      'energy_saving': ['energyAmount'],
      'water_conservation': ['waterAmount'],
      'knowledge_mastery': []
    };

    const required = requiredFields[achievementType] || [];
    return required.every(field => environmentalImpact[field] !== undefined);
  },

  isReasonableImpactValue: (achievementType, value) => {
    const limits = {
      'tree_planting': { min: 1, max: 1000 }, // trees
      'waste_segregation': { min: 0.1, max: 1000 }, // kg
      'energy_saving': { min: 0.1, max: 10000 }, // kWh
      'water_conservation': { min: 1, max: 100000 } // liters
    };

    const limit = limits[achievementType];
    return limit ? (value >= limit.min && value <= limit.max) : true;
  }
};

// Sanitization functions
const sanitize = {
  email: (email) => email.toLowerCase().trim(),
  name: (name) => name.trim().replace(/\s+/g, ' '),
  phone: (phone) => phone.replace(/\D/g, ''),
  text: (text) => text.trim().replace(/\s+/g, ' ')
};

module.exports = {
  commonSchemas,
  userSchemas,
  contentSchemas,
  achievementSchemas,
  iotSchemas,
  assessmentSchemas,
  validate,
  customValidators,
  sanitize
};