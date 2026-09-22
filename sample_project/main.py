from calculator import SimpleCalculator

def main():
    print("Welcome to the Sample Calculator App")
    calc = SimpleCalculator()
    
    print(f"10 + 5 = {calc.add(10, 5)}")
    print(f"20 - 7 = {calc.subtract(20, 7)}")
    print(f"3 * 4 = {calc.multiply(3, 4)}")
    # Test power function
    print(f"2 ** 8 = {calc.power(2, 8)}")
    
    try:
        print(f"15 / 3 = {calc.divide(15, 3)}")
        print(f"5 / 0 = {calc.divide(5, 0)}")
    except ValueError as e:
        print(f"Error: {e}")
        
    print("\nHistory:")
    for record in calc.get_history():
        print(f"- {record}")

if __name__ == "__main__":
    main()
