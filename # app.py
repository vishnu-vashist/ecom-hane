# app.py - Main Flask Application
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, FloatField, IntegerField, SelectField, FileField, PasswordField, BooleanField
from wtforms.validators import DataRequired, Email, Length
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from datetime import datetime, timedelta
import uuid
import json
from functools import wraps

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///ecommerce.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Database Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    loyalty_points = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    addresses = db.relationship('Address', backref='user', lazy=True, cascade='all, delete-orphan')
    orders = db.relationship('Order', backref='user', lazy=True)
    wishlist = db.relationship('Wishlist', backref='user', lazy=True, cascade='all, delete-orphan')

class Address(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    address_line1 = db.Column(db.String(200), nullable=False)
    address_line2 = db.Column(db.String(200))
    city = db.Column(db.String(50), nullable=False)
    state = db.Column(db.String(50), nullable=False)
    pincode = db.Column(db.String(10), nullable=False)
    is_default = db.Column(db.Boolean, default=False)

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    products = db.relationship('Product', backref='category', lazy=True)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    price = db.Column(db.Float, nullable=False)
    discounted_price = db.Column(db.Float)
    stock_quantity = db.Column(db.Integer, default=0)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    sku = db.Column(db.String(50), unique=True)
    fabric = db.Column(db.String(50))
    care_instructions = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    featured = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    images = db.relationship('ProductImage', backref='product', lazy=True, cascade='all, delete-orphan')
    variants = db.relationship('ProductVariant', backref='product', lazy=True, cascade='all, delete-orphan')
    reviews = db.relationship('Review', backref='product', lazy=True)

class ProductImage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    image_url = db.Column(db.String(200), nullable=False)
    is_primary = db.Column(db.Boolean, default=False)
    alt_text = db.Column(db.String(100))

class ProductVariant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    color = db.Column(db.String(30))
    size = db.Column(db.String(10))
    pattern = db.Column(db.String(50))
    additional_price = db.Column(db.Float, default=0)
    stock_quantity = db.Column(db.Integer, default=0)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(20), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, confirmed, shipped, delivered, cancelled
    payment_method = db.Column(db.String(20))  # card, upi, cod
    payment_status = db.Column(db.String(20), default='pending')
    shipping_address = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    items = db.relationship('OrderItem', backref='order', lazy=True, cascade='all, delete-orphan')

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    variant_id = db.Column(db.Integer, db.ForeignKey('product_variant.id'))
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    
    # Relationships
    product = db.relationship('Product', backref='order_items')
    variant = db.relationship('ProductVariant', backref='order_items')

class CartItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    session_id = db.Column(db.String(100))  # For guest users
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    variant_id = db.Column(db.Integer, db.ForeignKey('product_variant.id'))
    quantity = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    product = db.relationship('Product', backref='cart_items')
    variant = db.relationship('ProductVariant', backref='cart_items')

class Wishlist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    product = db.relationship('Product', backref='wishlist_items')

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1-5 stars
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', backref='reviews')

# Forms
class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Remember Me')

class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=4, max=20)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])

class ProductForm(FlaskForm):
    name = StringField('Product Name', validators=[DataRequired()])
    description = TextAreaField('Description')
    price = FloatField('Price', validators=[DataRequired()])
    discounted_price = FloatField('Discounted Price')
    stock_quantity = IntegerField('Stock Quantity', validators=[DataRequired()])
    category_id = SelectField('Category', coerce=int, validators=[DataRequired()])
    fabric = StringField('Fabric')
    care_instructions = TextAreaField('Care Instructions')

class AddressForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired()])
    phone = StringField('Phone Number', validators=[DataRequired()])
    address_line1 = StringField('Address Line 1', validators=[DataRequired()])
    address_line2 = StringField('Address Line 2')
    city = StringField('City', validators=[DataRequired()])
    state = StringField('State', validators=[DataRequired()])
    pincode = StringField('PIN Code', validators=[DataRequired()])

# Helper Functions
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('Access denied. Admin privileges required.', 'error')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

def get_cart_items():
    if current_user.is_authenticated:
        return CartItem.query.filter_by(user_id=current_user.id).all()
    else:
        session_id = session.get('session_id')
        if not session_id:
            session['session_id'] = str(uuid.uuid4())
            session_id = session['session_id']
        return CartItem.query.filter_by(session_id=session_id).all()

def generate_order_number():
    return f"ORD{datetime.now().strftime('%Y%m%d')}{str(uuid.uuid4())[:8].upper()}"

# Routes
@app.route('/')
def index():
    featured_products = Product.query.filter_by(featured=True, is_active=True).limit(8).all()
    categories = Category.query.all()
    return render_template('index.html', featured_products=featured_products, categories=categories)

@app.route('/products')
def products():
    page = request.args.get('page', 1, type=int)
    category_id = request.args.get('category', type=int)
    color = request.args.get('color')
    fabric = request.args.get('fabric')
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    sort_by = request.args.get('sort', 'name')
    
    query = Product.query.filter_by(is_active=True)
    
    # Apply filters
    if category_id:
        query = query.filter_by(category_id=category_id)
    if color:
        query = query.join(ProductVariant).filter(ProductVariant.color == color)
    if fabric:
        query = query.filter(Product.fabric == fabric)
    if min_price:
        query = query.filter(Product.price >= min_price)
    if max_price:
        query = query.filter(Product.price <= max_price)
    
    # Apply sorting
    if sort_by == 'price_low':
        query = query.order_by(Product.price.asc())
    elif sort_by == 'price_high':
        query = query.order_by(Product.price.desc())
    elif sort_by == 'newest':
        query = query.order_by(Product.created_at.desc())
    else:
        query = query.order_by(Product.name.asc())
    
    products = query.paginate(page=page, per_page=12, error_out=False)
    categories = Category.query.all()
    
    # Get unique colors and fabrics for filters
    colors = db.session.query(ProductVariant.color).distinct().filter(ProductVariant.color.isnot(None)).all()
    fabrics = db.session.query(Product.fabric).distinct().filter(Product.fabric.isnot(None)).all()
    
    return render_template('products.html', 
                         products=products, 
                         categories=categories,
                         colors=[c[0] for c in colors],
                         fabrics=[f[0] for f in fabrics])

@app.route('/product/<int:id>')
def product_detail(id):
    product = Product.query.get_or_404(id)
    related_products = Product.query.filter(
        Product.category_id == product.category_id,
        Product.id != product.id,
        Product.is_active == True
    ).limit(4).all()
    
    reviews = Review.query.filter_by(product_id=id).order_by(Review.created_at.desc()).all()
    
    return render_template('product_detail.html', 
                         product=product, 
                         related_products=related_products,
                         reviews=reviews)

@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    product_id = request.form.get('product_id', type=int)
    variant_id = request.form.get('variant_id', type=int)
    quantity = request.form.get('quantity', 1, type=int)
    
    product = Product.query.get_or_404(product_id)
    
    if current_user.is_authenticated:
        existing_item = CartItem.query.filter_by(
            user_id=current_user.id,
            product_id=product_id,
            variant_id=variant_id
        ).first()
        
        if existing_item:
            existing_item.quantity += quantity
        else:
            cart_item = CartItem(
                user_id=current_user.id,
                product_id=product_id,
                variant_id=variant_id,
                quantity=quantity
            )
            db.session.add(cart_item)
    else:
        session_id = session.get('session_id', str(uuid.uuid4()))
        session['session_id'] = session_id
        
        existing_item = CartItem.query.filter_by(
            session_id=session_id,
            product_id=product_id,
            variant_id=variant_id
        ).first()
        
        if existing_item:
            existing_item.quantity += quantity
        else:
            cart_item = CartItem(
                session_id=session_id,
                product_id=product_id,
                variant_id=variant_id,
                quantity=quantity
            )
            db.session.add(cart_item)
    
    db.session.commit()
    flash(f'{product.name} added to cart!', 'success')
    return redirect(url_for('product_detail', id=product_id))

@app.route('/cart')
def cart():
    cart_items = get_cart_items()
    total = sum(item.quantity * (item.product.discounted_price or item.product.price) for item in cart_items)
    return render_template('cart.html', cart_items=cart_items, total=total)

@app.route('/update_cart', methods=['POST'])
def update_cart():
    item_id = request.form.get('item_id', type=int)
    quantity = request.form.get('quantity', type=int)
    
    if quantity <= 0:
        return redirect(url_for('remove_from_cart', item_id=item_id))
    
    cart_item = CartItem.query.get_or_404(item_id)
    cart_item.quantity = quantity
    db.session.commit()
    
    flash('Cart updated!', 'success')
    return redirect(url_for('cart'))

@app.route('/remove_from_cart/<int:item_id>')
def remove_from_cart(item_id):
    cart_item = CartItem.query.get_or_404(item_id)
    db.session.delete(cart_item)
    db.session.commit()
    flash('Item removed from cart!', 'success')
    return redirect(url_for('cart'))

@app.route('/checkout')
def checkout():
    cart_items = get_cart_items()
    if not cart_items:
        flash('Your cart is empty!', 'error')
        return redirect(url_for('cart'))
    
    total = sum(item.quantity * (item.product.discounted_price or item.product.price) for item in cart_items)
    
    addresses = []
    if current_user.is_authenticated:
        addresses = Address.query.filter_by(user_id=current_user.id).all()
    
    return render_template('checkout.html', cart_items=cart_items, total=total, addresses=addresses)

@app.route('/place_order', methods=['POST'])
def place_order():
    cart_items = get_cart_items()
    if not cart_items:
        flash('Your cart is empty!', 'error')
        return redirect(url_for('cart'))
    
    # Get form data
    payment_method = request.form.get('payment_method')
    
    if current_user.is_authenticated:
        address_id = request.form.get('address_id', type=int)
        if address_id:
            address = Address.query.get_or_404(address_id)
            shipping_address = f"{address.name}\n{address.address_line1}\n{address.address_line2 or ''}\n{address.city}, {address.state} - {address.pincode}\nPhone: {address.phone}"
        else:
            flash('Please select a shipping address!', 'error')
            return redirect(url_for('checkout'))
    else:
        # Guest checkout
        name = request.form.get('name')
        phone = request.form.get('phone')
        address_line1 = request.form.get('address_line1')
        address_line2 = request.form.get('address_line2', '')
        city = request.form.get('city')
        state = request.form.get('state')
        pincode = request.form.get('pincode')
        
        shipping_address = f"{name}\n{address_line1}\n{address_line2}\n{city}, {state} - {pincode}\nPhone: {phone}"
    
    # Calculate total
    total = sum(item.quantity * (item.product.discounted_price or item.product.price) for item in cart_items)
    
    # Create order
    order = Order(
        order_number=generate_order_number(),
        user_id=current_user.id if current_user.is_authenticated else None,
        total_amount=total,
        payment_method=payment_method,
        payment_status='paid' if payment_method != 'cod' else 'pending',
        shipping_address=shipping_address
    )
    db.session.add(order)
    db.session.flush()  # Get order ID
    
    # Add order items
    for cart_item in cart_items:
        order_item = OrderItem(
            order_id=order.id,
            product_id=cart_item.product_id,
            variant_id=cart_item.variant_id,
            quantity=cart_item.quantity,
            price=cart_item.product.discounted_price or cart_item.product.price
        )
        db.session.add(order_item)
    
    # Clear cart
    for cart_item in cart_items:
        db.session.delete(cart_item)
    
    # Update loyalty points for registered users
    if current_user.is_authenticated:
        current_user.loyalty_points += int(total / 10)  # 1 point per ₹10 spent
    
    db.session.commit()
    
    flash(f'Order {order.order_number} placed successfully!', 'success')
    return redirect(url_for('order_confirmation', order_number=order.order_number))

@app.route('/order_confirmation/<order_number>')
def order_confirmation(order_number):
    if current_user.is_authenticated:
        order = Order.query.filter_by(order_number=order_number, user_id=current_user.id).first_or_404()
    else:
        order = Order.query.filter_by(order_number=order_number).first_or_404()
    
    return render_template('order_confirmation.html', order=order)

@app.route('/track_order', methods=['GET', 'POST'])
def track_order():
    order = None
    if request.method == 'POST':
        order_number = request.form.get('order_number')
        email = request.form.get('email')
        
        if current_user.is_authenticated:
            order = Order.query.filter_by(order_number=order_number, user_id=current_user.id).first()
        else:
            # For guest users, we would typically verify by email or phone
            # For simplicity, we'll just check order number
            order = Order.query.filter_by(order_number=order_number).first()
        
        if not order:
            flash('Order not found!', 'error')
    
    return render_template('track_order.html', order=order)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password_hash, form.password.data):
            login_user(user, remember=form.remember_me.data)
            
            # Merge guest cart with user cart
            session_id = session.get('session_id')
            if session_id:
                guest_items = CartItem.query.filter_by(session_id=session_id).all()
                for item in guest_items:
                    existing = CartItem.query.filter_by(
                        user_id=user.id,
                        product_id=item.product_id,
                        variant_id=item.variant_id
                    ).first()
                    
                    if existing:
                        existing.quantity += item.quantity
                        db.session.delete(item)
                    else:
                        item.user_id = user.id
                        item.session_id = None
                
                db.session.commit()
                session.pop('session_id', None)
            
            flash('Login successful!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('index'))
        else:
            flash('Invalid email or password!', 'error')
    
    return render_template('login.html', form=form)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = RegistrationForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data).first():
            flash('Email already registered!', 'error')
            return render_template('register.html', form=form)
        
        if User.query.filter_by(username=form.username.data).first():
            flash('Username already taken!', 'error')
            return render_template('register.html', form=form)
        
        user = User(
            username=form.username.data,
            email=form.email.data,
            password_hash=generate_password_hash(form.password.data)
        )
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/profile')
@login_required
def profile():
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    addresses = Address.query.filter_by(user_id=current_user.id).all()
    wishlist_items = Wishlist.query.filter_by(user_id=current_user.id).all()
    
    return render_template('profile.html', 
                         orders=orders, 
                         addresses=addresses,
                         wishlist_items=wishlist_items)

@app.route('/add_address', methods=['GET', 'POST'])
@login_required
def add_address():
    form = AddressForm()
    if form.validate_on_submit():
        # If this is the first address, make it default
        is_default = Address.query.filter_by(user_id=current_user.id).count() == 0
        
        address = Address(
            user_id=current_user.id,
            name=form.name.data,
            phone=form.phone.data,
            address_line1=form.address_line1.data,
            address_line2=form.address_line2.data,
            city=form.city.data,
            state=form.state.data,
            pincode=form.pincode.data,
            is_default=is_default
        )
        db.session.add(address)
        db.session.commit()
        
        flash('Address added successfully!', 'success')
        return redirect(url_for('profile'))
    
    return render_template('add_address.html', form=form)

@app.route('/wishlist')
@login_required
def wishlist():
    wishlist_items = Wishlist.query.filter_by(user_id=current_user.id).all()
    return render_template('wishlist.html', wishlist_items=wishlist_items)

@app.route('/add_to_wishlist/<int:product_id>')
@login_required
def add_to_wishlist(product_id):
    existing = Wishlist.query.filter_by(user_id=current_user.id, product_id=product_id).first()
    if not existing:
        wishlist_item = Wishlist(user_id=current_user.id, product_id=product_id)
        db.session.add(wishlist_item)
        db.session.commit()
        flash('Added to wishlist!', 'success')
    else:
        flash('Item already in wishlist!', 'info')
    
    return redirect(url_for('product_detail', id=product_id))

@app.route('/remove_from_wishlist/<int:product_id>')
@login_required
def remove_from_wishlist(product_id):
    wishlist_item = Wishlist.query.filter_by(user_id=current_user.id, product_id=product_id).first()
    if wishlist_item:
        db.session.delete(wishlist_item)
        db.session.commit()
        flash('Removed from wishlist!', 'success')
    
    return redirect(url_for('wishlist'))

# Admin Routes
@app.route('/admin')
@admin_required
def admin_dashboard():
    # Analytics data
    total_orders = Order.query.count()
    total_revenue = db.session.query(db.func.sum(Order.total_amount)).scalar() or 0
    total_customers = User.query.filter_by(is_admin=False).count()
    total_products = Product.query.count()
    
    # Recent orders
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()
    
    # Low stock products
    low_stock = Product.query.filter(Product.stock_quantity <= 5).all()
    
    return render_template('admin/dashboard.html',
                         total_orders=total_orders,
                         total_revenue=total_revenue,
                         total_customers=total_customers,
                         total_products=total_products,
                         recent_orders=recent_orders,
                         low_stock=low_stock)

@app.route('/admin/products')
@admin_required
def admin_products():
    page = request.args.get('page', 1, type=int)
    products = Product.query.order_by(Product.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False)
    return render_template('admin/products.html', products=products)

@app.route('/admin/add_product', methods=['GET', 'POST'])
@admin_required
def admin_add_product():
    form = ProductForm()
    form.category_id.choices = [(c.id, c.name) for c in Category.query.all()]
    
    if form.validate_on_submit():
        product = Product(
            name=form.name.data,
            description=form.description.data,
            price=form.price.data,
            discounted_price=form.discounted_price.data,
            stock_quantity=form.stock_quantity.data,
            category_id=form.category_id.data,
            fabric=form.fabric.data,
            care_instructions=form.care_instructions.data,
            sku=f"SKU{datetime.now().strftime('%Y%m%d')}{str(uuid.uuid4())[:6].upper()}"
        )
        db.session.add(product)
        db.session.commit()
        
        flash('Product added successfully!', 'success')
        return redirect(url_for('admin_products'))
    
    return render_template('admin/add_product.html', form=form)

@app.route('/admin/orders')
@admin_required
def admin_orders():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status')
    
    query = Order.query
    if status:
        query = query.filter_by(status=status)
    
    orders = query.order_by(Order.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False)
    
    return render_template('admin/orders.html', orders=orders)

@app.route('/admin/update_order_status', methods=['POST'])
@admin_required
def admin_update_order_status():
    order_id = request.form.get('order_id', type=int)
    new_status = request.form.get('status')
    
    order = Order.query.get_or_404(order_id)
    order.status = new_status
    db.session.commit()
    
    flash('Order status updated!', 'success')
    return redirect(url_for('admin_orders'))

# API Routes
@app.route('/api/search')
def api_search():
    query = request.args.get('q', '')
    if len(query) < 2:
        return jsonify([])
    
    products = Product.query.filter(
        Product.name.contains(query),
        Product.is_active == True
    ).limit(10).all()
    
    results = [{
        'id': p.id,
        'name': p.name,
        'price': p.discounted_price or p.price,
        'image': p.images[0].image_url if p.images else '/static/images/placeholder.jpg'
    } for p in products]
    
    return jsonify(results)

@app.route('/api/cart_count')
def api_cart_count():
    cart_items = get_cart_items()
    count = sum(item.quantity for item in cart_items)
    return jsonify({'count': count})

# Initialize database and create sample data
def init_db():
    with app.app_context():
        db.create_all()
        
        # Create admin user if doesn't exist
        admin = User.query.filter_by(email='admin@example.com').first()
        if not admin:
            admin = User(
                username='admin',
                email='admin@example.com',
                password_hash=generate_password_hash('admin123'),
                is_admin=True
            )
            db.session.add(admin)
        
        # Create categories if they don't exist
        categories_data = [
            {'name': 'Dress Materials', 'description': 'Beautiful dress materials for all occasions'},
            {'name': 'Gift Hampers', 'description': 'Curated gift hampers for special occasions'},
            {'name': 'Sarees', 'description': 'Traditional and designer sarees'},
            {'name': 'Accessories', 'description': 'Fashion accessories and jewelry'}
        ]
        
        for cat_data in categories_data:
            if not Category.query.filter_by(name=cat_data['name']).first():
                category = Category(**cat_data)
                db.session.add(category)
        
        # Create sample products if they don't exist
        if Product.query.count() == 0:
            dress_material_cat = Category.query.filter_by(name='Dress Materials').first()
            gift_hamper_cat = Category.query.filter_by(name='Gift Hampers').first()
            
            sample_products = [
                {
                    'name': 'Cotton Floral Print Dress Material',
                    'description': 'Beautiful cotton dress material with vibrant floral prints. Perfect for casual wear.',
                    'price': 899.0,
                    'discounted_price': 699.0,
                    'stock_quantity': 50,
                    'category_id': dress_material_cat.id if dress_material_cat else 1,
                    'fabric': 'Cotton',
                    'care_instructions': 'Machine wash cold, do not bleach',
                    'featured': True,
                    'sku': 'DM001'
                },
                {
                    'name': 'Silk Wedding Gift Hamper',
                    'description': 'Luxurious wedding gift hamper with silk items and traditional sweets.',
                    'price': 2499.0,
                    'discounted_price': 1999.0,
                    'stock_quantity': 25,
                    'category_id': gift_hamper_cat.id if gift_hamper_cat else 2,
                    'care_instructions': 'Handle with care',
                    'featured': True,
                    'sku': 'GH001'
                },
                {
                    'name': 'Chiffon Printed Dress Material',
                    'description': 'Elegant chiffon dress material with contemporary prints.',
                    'price': 1299.0,
                    'stock_quantity': 30,
                    'category_id': dress_material_cat.id if dress_material_cat else 1,
                    'fabric': 'Chiffon',
                    'care_instructions': 'Dry clean only',
                    'sku': 'DM002'
                }
            ]
            
            for prod_data in sample_products:
                product = Product(**prod_data)
                db.session.add(product)
                db.session.flush()
                
                # Add sample images
                sample_image = ProductImage(
                    product_id=product.id,
                    image_url='/static/images/placeholder-product.jpg',
                    is_primary=True,
                    alt_text=product.name
                )
                db.session.add(sample_image)
                
                # Add sample variants
                if product.fabric == 'Cotton':
                    variants = [
                        {'color': 'Red', 'size': 'M', 'pattern': 'Floral', 'stock_quantity': 15},
                        {'color': 'Blue', 'size': 'M', 'pattern': 'Floral', 'stock_quantity': 20},
                        {'color': 'Green', 'size': 'L', 'pattern': 'Floral', 'stock_quantity': 15}
                    ]
                elif product.fabric == 'Chiffon':
                    variants = [
                        {'color': 'Pink', 'size': 'M', 'pattern': 'Abstract', 'stock_quantity': 10},
                        {'color': 'Purple', 'size': 'L', 'pattern': 'Abstract', 'stock_quantity': 20}
                    ]
                else:
                    variants = [
                        {'color': 'Gold', 'size': 'One Size', 'pattern': 'Traditional', 'stock_quantity': 25}
                    ]
                
                for var_data in variants:
                    variant = ProductVariant(product_id=product.id, **var_data)
                    db.session.add(variant)
        
        db.session.commit()

if __name__ == '__main__':
    init_db()
    app.run(debug=True)